
class QueryBuilder:

    def __init__(self):
        pass

    # -----------------------------------------
    # 1. Extract metric name and aggregation
    # -----------------------------------------

    def normalize_metric(self, metric):

        # Example: "Revenue"
        if isinstance(metric, str):

            return {
                "name": metric.strip(),
                "aggregation": ""
            }

        # Example:
        # {"name": "artist count", "aggregation": "COUNT"}
        if isinstance(metric, dict):

            return {
                "name": str(
                    metric.get("name") or ""
                ).strip(),

                "aggregation": str(
                    metric.get("aggregation") or ""
                ).strip()
            }

        raise TypeError(
            f"Unsupported metric type: {type(metric).__name__}"
        )

    # -----------------------------------------
    # 2. Build entity queries
    # -----------------------------------------

    def build_entity_queries(self, entities):

        queries = []

        for entity in entities:

            queries.append(
                f"{entity} database table schema, "
                f"columns, primary keys and description"
            )

        return queries

    # -----------------------------------------
    # 3. Build metric queries
    # -----------------------------------------

    def build_metric_queries(self, metrics):

        queries = []

        for metric in metrics:

            normalized = self.normalize_metric(metric)

            metric_name = normalized["name"]

            aggregation = normalized["aggregation"]

            if not metric_name:
                continue

            queries.append(
                f"{metric_name} business definition, "
                f"{aggregation} calculation, "
                f"required database tables and columns"
            )

        return queries

    # -----------------------------------------
    # 4. Build relationship queries
    # -----------------------------------------

    def build_relationship_queries(
        self,
        entities,
        metrics
    ):

        queries = []

        # Relationships between multiple entities
        if len(entities) > 1:

            entity_text = ", ".join(entities)

            queries.append(
                f"Database foreign keys and join "
                f"relationships between {entity_text}"
            )

        # Relationships required for metrics
        if entities and metrics:

            entity_text = ", ".join(entities)

            metric_names = []

            for metric in metrics:

                normalized = self.normalize_metric(metric)

                if normalized["name"]:

                    metric_names.append(
                        normalized["name"]
                    )

            # Join strings instead of dictionaries
            metric_text = ", ".join(metric_names)

            if metric_text:

                queries.append(
                    f"Database schema, tables, columns "
                    f"and relationships required to "
                    f"calculate {metric_text} "
                    f"by {entity_text}"
                )

        return queries

    # -----------------------------------------
    # 5. Main query builder
    # -----------------------------------------

    def build_queries(
        self,
        supervisor_output,
        original_query=None
    ):

        # Support complete SupervisorResult dictionaries
        # as well as nested understanding dictionaries
        understanding = supervisor_output.get(
            "understanding",
            supervisor_output
        )

        entities = understanding.get(
            "entities", []
        ) or []

        metrics = understanding.get(
            "metrics", []
        ) or []

        queries = []

        # Original user query
        if original_query:

            queries.append(
                original_query.strip()
            )

        # Entity queries
        queries.extend(
            self.build_entity_queries(entities)
        )

        # Metric queries
        queries.extend(
            self.build_metric_queries(metrics)
        )

        # Relationship queries
        queries.extend(
            self.build_relationship_queries(
                entities,
                metrics
            )
        )

        # Remove empty and duplicate queries
        queries = list(dict.fromkeys(
            query.strip()
            for query in queries
            if query and query.strip()
        ))

        # Debugging
        print("\nGenerated retrieval queries:")

        for index, query in enumerate(
            queries,
            start=1
        ):

            print(f"{index}. {query}")

        return queries


# -----------------------------------------
# Independent testing
# -----------------------------------------

if __name__ == "__main__":

    query_builder = QueryBuilder()

    supervisor_output = {
        "entities": ["Artist"],
        "metrics": [
            {
                "name": "artist count",
                "aggregation": "COUNT"
            }
        ]
    }

    queries = query_builder.build_queries(
        supervisor_output=supervisor_output,
        original_query="How many artists are there?"
    )

    print("\nFinal queries:")

    print(queries)
