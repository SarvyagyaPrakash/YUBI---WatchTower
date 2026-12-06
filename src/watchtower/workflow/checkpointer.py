"""PostgreSQL/SQLAlchemy-backed LangGraph BaseCheckpointSaver.

Persists workflow checkpoints across restarts and supports interrupt()/Command(resume=...)
without requiring Redis Stack / RediSearch modules.
"""

from collections.abc import AsyncIterator, Iterator, Sequence
from typing import Any

from langchain_core.runnables import RunnableConfig
from langgraph.checkpoint.base import (
    BaseCheckpointSaver,
    ChannelVersions,
    Checkpoint,
    CheckpointMetadata,
    CheckpointTuple,
    get_checkpoint_id,
)
from sqlalchemy import desc, select

from watchtower.persistence.database import DatabaseManager
from watchtower.persistence.models import LangGraphCheckpointModel, LangGraphWriteModel


class SQLAlchemyCheckpointSaver(BaseCheckpointSaver[str]):
    """Persistent LangGraph checkpointer backed by `langgraph_checkpoints` table."""

    def __init__(self, db: DatabaseManager) -> None:
        super().__init__()
        self.db = db

    def get_tuple(self, config: RunnableConfig) -> CheckpointTuple | None:
        raise NotImplementedError("Use async aget_tuple with WatchTowerAuditWorkflow")

    def list(
        self,
        config: RunnableConfig | None,
        *,
        filter: dict[str, Any] | None = None,
        before: RunnableConfig | None = None,
        limit: int | None = None,
    ) -> Iterator[CheckpointTuple]:
        raise NotImplementedError("Use async alist with WatchTowerAuditWorkflow")

    def put(
        self,
        config: RunnableConfig,
        checkpoint: Checkpoint,
        metadata: CheckpointMetadata,
        new_versions: ChannelVersions,
    ) -> RunnableConfig:
        raise NotImplementedError("Use async aput with WatchTowerAuditWorkflow")

    def put_writes(
        self,
        config: RunnableConfig,
        writes: Sequence[tuple[str, Any]],
        task_id: str,
        task_path: str = "",
    ) -> None:
        raise NotImplementedError("Use async aput_writes with WatchTowerAuditWorkflow")

    async def aget_tuple(self, config: RunnableConfig) -> CheckpointTuple | None:
        thread_id = str(config["configurable"]["thread_id"])
        checkpoint_ns = str(config["configurable"].get("checkpoint_ns", ""))
        checkpoint_id = get_checkpoint_id(config)

        async with self.db.session() as session:
            stmt = select(LangGraphCheckpointModel).where(
                LangGraphCheckpointModel.thread_id == thread_id,
                LangGraphCheckpointModel.checkpoint_ns == checkpoint_ns,
            )
            if checkpoint_id:
                stmt = stmt.where(LangGraphCheckpointModel.checkpoint_id == checkpoint_id)
            else:
                stmt = stmt.order_by(desc(LangGraphCheckpointModel.id)).limit(1)

            row = (await session.execute(stmt)).scalar_one_or_none()
            if row is None:
                return None

            ckpt_type, _, meta_type = row.type_str.partition("|")
            checkpoint = self.serde.loads_typed((ckpt_type, row.checkpoint_blob))
            metadata = self.serde.loads_typed((meta_type or "msgpack", row.metadata_blob))
            writes_rows = (
                await session.execute(
                    select(LangGraphWriteModel)
                    .where(
                        LangGraphWriteModel.thread_id == thread_id,
                        LangGraphWriteModel.checkpoint_ns == checkpoint_ns,
                        LangGraphWriteModel.checkpoint_id == row.checkpoint_id,
                    )
                    .order_by(LangGraphWriteModel.idx.asc())
                )
            ).scalars().all()
            pending_writes = [
                (
                    w.task_id,
                    w.channel,
                    self.serde.loads_typed((w.type_str, w.value_blob)),
                )
                for w in writes_rows
            ]
            parent_config: RunnableConfig | None = None
            if row.parent_checkpoint_id:
                parent_config = {
                    "configurable": {
                        "thread_id": thread_id,
                        "checkpoint_ns": checkpoint_ns,
                        "checkpoint_id": row.parent_checkpoint_id,
                    }
                }
            return CheckpointTuple(
                config={
                    "configurable": {
                        "thread_id": thread_id,
                        "checkpoint_ns": checkpoint_ns,
                        "checkpoint_id": row.checkpoint_id,
                    }
                },
                checkpoint=checkpoint,
                metadata=metadata,
                parent_config=parent_config,
                pending_writes=pending_writes,
            )

    async def alist(
        self,
        config: RunnableConfig | None,
        *,
        filter: dict[str, Any] | None = None,
        before: RunnableConfig | None = None,
        limit: int | None = None,
    ) -> AsyncIterator[CheckpointTuple]:
        if config is None:
            return
        thread_id = str(config["configurable"]["thread_id"])
        checkpoint_ns = str(config["configurable"].get("checkpoint_ns", ""))
        async with self.db.session() as session:
            stmt = (
                select(LangGraphCheckpointModel)
                .where(
                    LangGraphCheckpointModel.thread_id == thread_id,
                    LangGraphCheckpointModel.checkpoint_ns == checkpoint_ns,
                )
                .order_by(desc(LangGraphCheckpointModel.id))
            )
            if limit:
                stmt = stmt.limit(limit)
            rows = (await session.execute(stmt)).scalars().all()
            for row in rows:
                ckpt_type, _, meta_type = row.type_str.partition("|")
                yield CheckpointTuple(
                    config={
                        "configurable": {
                            "thread_id": thread_id,
                            "checkpoint_ns": checkpoint_ns,
                            "checkpoint_id": row.checkpoint_id,
                        }
                    },
                    checkpoint=self.serde.loads_typed((ckpt_type, row.checkpoint_blob)),
                    metadata=self.serde.loads_typed((meta_type or "msgpack", row.metadata_blob)),
                    parent_config=None,
                    pending_writes=[],
                )

    async def aput(
        self,
        config: RunnableConfig,
        checkpoint: Checkpoint,
        metadata: CheckpointMetadata,
        new_versions: ChannelVersions,
    ) -> RunnableConfig:
        thread_id = str(config["configurable"]["thread_id"])
        checkpoint_ns = str(config["configurable"].get("checkpoint_ns", ""))
        parent_id = get_checkpoint_id(config)
        ckpt_type, blob = self.serde.dumps_typed(checkpoint)
        meta_type, meta_blob = self.serde.dumps_typed(metadata)
        type_str = f"{ckpt_type}|{meta_type}"

        async with self.db.session() as session:
            existing = (
                await session.execute(
                    select(LangGraphCheckpointModel).where(
                        LangGraphCheckpointModel.thread_id == thread_id,
                        LangGraphCheckpointModel.checkpoint_ns == checkpoint_ns,
                        LangGraphCheckpointModel.checkpoint_id == checkpoint["id"],
                    )
                )
            ).scalar_one_or_none()
            if existing is None:
                session.add(
                    LangGraphCheckpointModel(
                        thread_id=thread_id,
                        checkpoint_ns=checkpoint_ns,
                        checkpoint_id=checkpoint["id"],
                        parent_checkpoint_id=parent_id,
                        type_str=type_str,
                        checkpoint_blob=blob,
                        metadata_blob=meta_blob,
                    )
                )
            else:
                existing.type_str = type_str
                existing.checkpoint_blob = blob
                existing.metadata_blob = meta_blob

        return {
            "configurable": {
                "thread_id": thread_id,
                "checkpoint_ns": checkpoint_ns,
                "checkpoint_id": checkpoint["id"],
            }
        }

    async def aput_writes(
        self,
        config: RunnableConfig,
        writes: Sequence[tuple[str, Any]],
        task_id: str,
        task_path: str = "",
    ) -> None:
        thread_id = str(config["configurable"]["thread_id"])
        checkpoint_ns = str(config["configurable"].get("checkpoint_ns", ""))
        checkpoint_id = str(config["configurable"].get("checkpoint_id", ""))
        async with self.db.session() as session:
            for idx, (channel, value) in enumerate(writes):
                type_str, blob = self.serde.dumps_typed(value)
                session.add(
                    LangGraphWriteModel(
                        thread_id=thread_id,
                        checkpoint_ns=checkpoint_ns,
                        checkpoint_id=checkpoint_id,
                        task_id=task_id,
                        idx=idx,
                        channel=channel,
                        type_str=type_str,
                        value_blob=blob,
                    )
                )
