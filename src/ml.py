import argparse
import json
import os

FEATURES = ["price", "price_ratio", "user_bucket"]
LABEL = "converteu"


def resolve_input(path):
    if os.path.isdir(path):
        candidate = os.path.join(path, "features.parquet")
        if os.path.exists(candidate):
            return candidate
    return path


def load_features(path):
    import pandas as pd

    return pd.read_parquet(resolve_input(path))


def compute_accuracy(df):
    from sklearn.metrics import accuracy_score
    from sklearn.model_selection import train_test_split
    from sklearn.tree import DecisionTreeClassifier

    missing = [c for c in FEATURES + [LABEL] if c not in df.columns]
    if missing:
        raise KeyError(f"colunas ausentes em features.parquet: {missing}")

    X = df[FEATURES]
    y = df[LABEL]
    X_train, X_test, y_train, y_test = train_test_split(
        X, y, test_size=0.3, random_state=42, shuffle=True
    )
    model = DecisionTreeClassifier(random_state=42)
    model.fit(X_train, y_train)
    accuracy = accuracy_score(y_test, model.predict(X_test))
    return round(float(accuracy), 4)


def write_metrics(path, accuracy):
    with open(path, "w", encoding="utf-8",) as f:
        json.dump({"accuracy": accuracy}, f, sort_keys=True)
        f.write("\n")


def run(input_path, output_path):
    df = load_features(input_path)
    write_metrics(output_path, compute_accuracy(df))


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--input", required=True)
    parser.add_argument("--output", required=True)
    args = parser.parse_args()
    run(args.input, args.output)


if __name__ == "__main__":
    main()