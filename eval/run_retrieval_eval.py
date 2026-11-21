
"""Run the MEM-OS retrieval evaluation on a temporary database."""

from tempfile import TemporaryDirectory

from memos.storage.db import Store
from eval.retrieval_dataset import MEMORIES, QUERIES


def run_evaluation():
    with TemporaryDirectory() as temp_dir:
        store = Store(temp_dir)

        try:
            # Insert the 30 dataset memories and map dataset IDs to database IDs.
            id_map = {}

            for item in MEMORIES:
                db_id = store.add_memory(
                    type=item["type"],
                    content=item["content"],
                    source="developer",
                )
                id_map[item["id"]] = db_id

            print(f"Loaded {len(id_map)} memories.")
            print("\nRetrieval results")
            print("-" * 70)

            precision_scores = []

            for number, item in enumerate(QUERIES, start=1):
                query = item["query"]
                relevant_ids = set(item["relevant_ids"])

                results = store.search(query, limit=5)

                # Convert database IDs back to dataset IDs.
                reverse_map = {
                    db_id: dataset_id
                    for dataset_id, db_id in id_map.items()
                }

                retrieved_ids = [
                    reverse_map[memory["id"]]
                    for memory in results
                ]

                hits = [
                    memory_id
                    for memory_id in retrieved_ids
                    if memory_id in relevant_ids
                ]

                precision_at_5 = len(hits) / 5
                precision_scores.append(precision_at_5)

                print(f"\nQuery {number}: {query}")
                print(f"Expected relevant: {sorted(relevant_ids)}")
                print(f"Retrieved top 5:   {retrieved_ids}")
                print(f"Relevant hits:     {hits}")
                print(f"Precision@5:       {precision_at_5:.2f}")

            average_precision = sum(precision_scores) / len(precision_scores)

            print("\n" + "=" * 70)
            print(f"Total queries: {len(QUERIES)}")
            print(f"Average Precision@5: {average_precision:.4f}")
            print(f"Average Precision@5 (%): {average_precision * 100:.2f}%")
            print("=" * 70)

        finally:
            store.conn.close()


if __name__ == "__main__":
    run_evaluation()
