import argparse
import json
import math
import os

FIELD_ORDER = ("product_id", "category", "brand", "price", "title")


def to_int(value):
    if isinstance(value, bool):
        raise ValueError(f"product_id inválido: {value!r}")
    if isinstance(value, int):
        return value
    if isinstance(value, float):
        if math.isfinite(value) and value.is_integer():
            return int(value)
        raise ValueError(f"product_id inválido: {value!r}")
    if isinstance(value, str):
        text = value.strip()
        try:
            return int(text)
        except ValueError:
            as_float = float(text)
            if math.isfinite(as_float) and as_float.is_integer():
                return int(as_float)
    raise ValueError(f"product_id inválido: {value!r}")


def to_float(value):
    if value is None:
        return None
    if isinstance(value, bool):
        raise ValueError(f"price inválido: {value!r}")
    result = float(value.strip() if isinstance(value, str) else value)
    if not math.isfinite(result):
        raise ValueError(f"price inválido: {value!r}")
    return result


def normalize_product(raw):
    if not isinstance(raw, dict):
        raise ValueError(f"produto deve ser um objeto: {raw!r}")
    if raw.get("product_id") is None:
        raise ValueError(f"produto sem product_id: {raw!r}")
    product = {}
    for field in FIELD_ORDER:
        value = raw.get(field)
        if field == "product_id":
            value = to_int(value)
        elif field == "price":
            value = to_float(value)
        product[field] = value
    return product


def parse(text):
    data = json.loads(text)
    if not isinstance(data, list):
        raise ValueError("o catálogo deve ser um array de produtos")
    return [normalize_product(item) for item in data]


def print_catalog(products):
    return json.dumps(products, ensure_ascii=False, indent=2)


class Collection:
    def __init__(self, documents=None):
        self.documents = []
        if documents:
            self.insert_many(documents)

    def insert_many(self, documents):
        self.documents.extend(dict(d) for d in documents)

    def aggregate(self, pipeline):
        docs = self.documents
        for stage in pipeline:
            (op, spec), = stage.items()
            if op == "$match":
                docs = [d for d in docs if matches(d, spec)]
            elif op == "$group":
                docs = group(docs, spec)
            elif op == "$sort":
                docs = sort_docs(docs, spec)
            else:
                raise ValueError(f"estágio de agregação não suportado: {op}")
        return docs


def matches(doc, spec):
    for field, condition in spec.items():
        value = doc.get(field)
        if isinstance(condition, dict):
            for op, arg in condition.items():
                if op == "$ne" and not value != arg:
                    return False
                if op == "$eq" and not value == arg:
                    return False
                if op not in ("$ne", "$eq"):
                    raise ValueError(f"operador não suportado: {op}")
        elif value != condition:
            return False
    return True


def field_path(spec):
    if not (isinstance(spec, str) and spec.startswith("$")):
        raise ValueError(f"caminho de campo inválido: {spec!r}")
    return spec[1:]


def group(docs, spec):
    key_field = field_path(spec["_id"])
    accumulators = {k: v for k, v in spec.items() if k != "_id"}
    groups = {}
    for doc in docs:
        key = doc.get(key_field)
        bucket = groups.setdefault(key, {"_id": key})
        for name, acc in accumulators.items():
            (op, operand), = acc.items()
            if op != "$sum":
                raise ValueError(f"acumulador não suportado: {op}")
            if isinstance(operand, str):
                amount = doc.get(field_path(operand)) or 0
            else:
                amount = operand
            bucket[name] = bucket.get(name, 0) + amount
    return list(groups.values())


def sort_docs(docs, spec):
    result = list(docs)
    for field, direction in reversed(list(spec.items())):
        result.sort(key=lambda d: d[field], reverse=direction < 0)
    return result


CATEGORY_COUNT_PIPELINE = [
    {"$match": {"category": {"$ne": None}}},
    {"$group": {"_id": "$category", "count": {"$sum": 1}}},
    {"$sort": {"_id": 1}},
]


def count_by_category(products):
    catalog = Collection(products)
    rows = catalog.aggregate(CATEGORY_COUNT_PIPELINE)
    return {str(row["_id"]): row["count"] for row in rows}


def run(input_path, output_path):
    if os.path.isdir(input_path):
        input_path = os.path.join(input_path, "products.json")
    with open(input_path, encoding="utf-8") as f:
        products = parse(f.read())
    result = count_by_category(products)
    with open(output_path, "w", encoding="utf-8", newline="\n") as f:
        json.dump(result, f, ensure_ascii=False, sort_keys=True, indent=2)
        f.write("\n")


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--input", required=True)
    parser.add_argument("--output", required=True)
    args = parser.parse_args()
    run(args.input, args.output)


if __name__ == "__main__":
    main()