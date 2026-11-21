
"""Benchmark MEM-OS insertion, model loading, indexing, and search."""

from tempfile import TemporaryDirectory
from time import perf_counter

from memos.retrieval.embeddings import get_model
from memos.storage.db import Store


def run_benchmark():
    total_memories = 1000

    with TemporaryDirectory() as temp_dir:
        store = Store(temp_dir)

        try:
            # 1. Measure memory insertion time.
            start = perf_counter()

            for i in range(total_memories):
                store.add_memory(
                    type="decision",
                    content=(
                        f"Benchmark memory number {i}: "
                        f"project uses technology {i % 20}."
                    ),
                    source="developer",
                )

            insertion_time = perf_counter() - start

            print("\nMEM-OS PERFORMANCE BENCHMARK")
            print("=" * 50)
            print(f"Memories inserted: {total_memories}")
            print(f"Insertion time: {insertion_time:.4f} seconds")

            # 2. Measure embedding model loading separately.
            start = perf_counter()
            get_model()
            model_load_time = perf_counter() - start

            print(f"Model loading time: {model_load_time:.4f} seconds")

            # 3. Measure embedding generation and FAISS index building.
            start = perf_counter()
            index = store._get_semantic_index()
            index_build_time = perf_counter() - start

            print(f"Index size: {index.index.ntotal}")
            print(
                f"Embedding + index-building time: "
                f"{index_build_time:.4f} seconds"
            )

            # 4. Warm up search before measuring latency.
            query = "Which technology does the project use?"
            store.search(query, limit=5)

            # 5. Measure repeated search operations.
            search_runs = 10
            search_times = []

            for _ in range(search_runs):
                start = perf_counter()
                results = store.search(query, limit=5)
                elapsed = perf_counter() - start
                search_times.append(elapsed)

            average_search_time = sum(search_times) / search_runs
            minimum_search_time = min(search_times)
            maximum_search_time = max(search_times)

            print("\nSEARCH PERFORMANCE")
            print("-" * 50)
            print(f"Search runs: {search_runs}")
            print(
                f"Average search latency: "
                f"{average_search_time * 1000:.2f} ms"
            )
            print(
                f"Minimum search latency: "
                f"{minimum_search_time * 1000:.2f} ms"
            )
            print(
                f"Maximum search latency: "
                f"{maximum_search_time * 1000:.2f} ms"
            )
            print(f"Last search returned: {len(results)} memories")

            print("\n" + "=" * 50)
            print("BENCHMARK COMPLETED")
            print("=" * 50)

        finally:
            store.conn.close()


if __name__ == "__main__":
    run_benchmark()
