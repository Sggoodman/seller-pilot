-- pgvector 扩展：首次建库时由容器自动执行；后端启动时也会兜底执行一次
CREATE EXTENSION IF NOT EXISTS vector;
