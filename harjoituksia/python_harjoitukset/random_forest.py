import numpy as np
from numpy.typing import NDArray


class TreeNode:
    def __init__(self):
        self.threshold: float | None = None
        self.left: TreeNode | None = None
        self.right: TreeNode | None = None
        self.prediction: int | None = None
        self.feature_index: int | None = None


def class_proportions(labels):
    _, counts = np.unique(labels, return_counts=True)
    return counts / len(labels)


def majority_class(labels) -> int:
    classes, counts = np.unique(labels, return_counts=True)
    return int(classes[np.argmax(counts)])


def gini_impurity(proportions):
    return 1 - np.sum(np.square(proportions))


def is_pure(labels):
    return len(labels) > 0 and np.all(labels == labels[0])


def split_data(X, y, threshold, feature_index: int):
    left_mask = X[:, feature_index] <= threshold
    right_mask = X[:, feature_index] > threshold

    left_X = X[left_mask]
    left_y = y[left_mask]

    right_X = X[right_mask]
    right_y = y[right_mask]

    return left_X, left_y, right_X, right_y


def get_splittable_features(X) -> NDArray:
    minimums = X.min(axis=0)
    maximums = X.max(axis=0)

    splittable = minimums != maximums

    return np.flatnonzero(splittable)


def weighted_gini_impurity(left_y, right_y):
    total_samples = len(left_y) + len(right_y)

    left_proportions = class_proportions(left_y)
    right_proportions = class_proportions(right_y)

    left_impurity = gini_impurity(left_proportions)
    right_impurity = gini_impurity(right_proportions)

    left_weight = len(left_y) / total_samples
    right_weight = len(right_y) / total_samples

    return (
        left_weight * left_impurity
        + right_weight * right_impurity
    )


def generate_thresholds(X, feature_index: int, count=5):
    feature_min = X[:, feature_index].min()
    feature_max = X[:, feature_index].max()

    return np.random.uniform(feature_min, feature_max, size=count)


def generate_exhaustive_thresholds(X, feature_index: int) -> NDArray:
    column = X[:, feature_index]
    uniques = np.unique(column)

    thresholds = []

    for i in range(len(uniques) - 1):
        threshold = (float(uniques[i]) + float(uniques[i + 1])) / 2
        thresholds.append(threshold)

    return np.array(thresholds)


def evaluate_threshold(X, y, threshold, feature_index: int):
    _, left_y, _, right_y = split_data(X, y, threshold, feature_index)

    # Reject splits that produce empty groups
    if len(left_y) == 0 or len(right_y) == 0:
        return float("inf")

    return weighted_gini_impurity(left_y, right_y)


def find_best_threshold(
    X, y, count=5, feature_count=2, exhaustive=False
) -> tuple[float | None, float, int | None]:
    best_score = float("inf")
    best_threshold: float | None = None
    best_feature: int | None = None

    for feature_index in select_features(X, count=feature_count):
        if exhaustive:
            thresholds = generate_exhaustive_thresholds(X, feature_index)
        else:
            thresholds = generate_thresholds(X, feature_index, count)

        for threshold in thresholds:
            score = evaluate_threshold(X, y, threshold, feature_index)

            if score < best_score:
                best_score = score
                best_threshold = threshold
                best_feature = int(feature_index)

    if best_threshold is None or best_feature is None:
        return None, float("inf"), None

    return float(best_threshold), float(best_score), best_feature


def predict(x, node: TreeNode):
    current_node = node

    while current_node.threshold is not None:
        if current_node.left is None or current_node.right is None:
            raise ValueError("Decision node is missing a child")

        if current_node.feature_index is None:
            raise ValueError("Decision node is missing a feature index")

        if x[current_node.feature_index] <= current_node.threshold:
            current_node = current_node.left
        else:
            current_node = current_node.right

    return current_node.prediction


def create_leaf(labels) -> TreeNode:
    new_treenode = TreeNode()
    new_treenode.prediction = majority_class(labels)

    return new_treenode


def create_decision_node(
    threshold: float,
    left: TreeNode,
    right: TreeNode,
    feature_index: int
) -> TreeNode:
    new_treenode = TreeNode()
    new_treenode.threshold = threshold
    new_treenode.left = left
    new_treenode.right = right
    new_treenode.feature_index = feature_index

    return new_treenode


def build_tree(
    X, y, depth=0, max_depth=2,
    threshold_count=5, feature_count=2,
    exhaustive=False
) -> TreeNode:
    if depth >= max_depth or is_pure(y) or is_unsplittable(X):
        return create_leaf(y)

    best_threshold, best_score, best_feature = find_best_threshold(
        X, y, count=threshold_count,
        feature_count=feature_count,
        exhaustive=exhaustive
    )

    if best_threshold is None or best_feature is None:
        return create_leaf(y)

    parent_gini = gini_impurity(class_proportions(y))
    gain = parent_gini - best_score

    if gain <= 0:
        return create_leaf(y)

    left_X, left_y, right_X, right_y = split_data(
        X, y, best_threshold, best_feature
    )

    left_node = build_tree(
        left_X, left_y, depth + 1, max_depth,
        threshold_count, feature_count,
        exhaustive
    )

    right_node = build_tree(
        right_X, right_y, depth + 1, max_depth,
        threshold_count, feature_count,
        exhaustive
    )

    return create_decision_node(
        best_threshold,
        left_node,
        right_node,
        best_feature
    )


def build_forest(
    X, y, n_trees=3, max_depth=2,
    threshold_count=5, feature_count=2,
    exhaustive=False
) -> list[TreeNode]:
    tree_list = []

    for _ in range(n_trees):
        sampled_X, sampled_y = bootstrap_sample(X, y)
        new_tree = build_tree(
            sampled_X, sampled_y,
            max_depth=max_depth,
            threshold_count=threshold_count,
            feature_count=feature_count,
            exhaustive=exhaustive
        )
        tree_list.append(new_tree)

    return tree_list


def predict_forest(x, forest: list[TreeNode]) -> int:
    prediction_list = []
    for tree in forest:
        prediction = predict(x, tree)
        prediction_list.append(prediction)

    return majority_class(prediction_list)


def forest_accuracy(X, y, forest: list[TreeNode]) -> float:
    correct_predictions = 0
    for measurement, label in zip(X, y):
        prediction = predict_forest(measurement, forest)
        if label == prediction:
            correct_predictions += 1

    return correct_predictions / len(y)


def bootstrap_sample(X, y) -> tuple[NDArray, NDArray]:
    indices = np.random.choice(len(X), size=len(X), replace=True)

    sampled_X = X[indices]
    sampled_y = y[indices]

    return sampled_X, sampled_y


def generate_samples(centers, samples_per_class=100, noise_std=30):
    X = []
    y = []

    for label, center in enumerate(centers):
        noise = np.random.normal(
            0, noise_std, size=(samples_per_class, 3)
        )

        samples = np.clip(center + noise, 1200, 1800)
        labels = np.full(samples_per_class, label)

        X.append(samples)
        y.append(labels)

    return np.concatenate(X), np.concatenate(y)


def generate_mixed_samples(
    centers, samples_per_class, noise_levels
):
    X = []
    y = []

    for noise in noise_levels:
        samples, labels = generate_samples(
            centers,
            samples_per_class=samples_per_class,
            noise_std=noise
        )

        X.append(samples)
        y.append(labels)

    return np.concatenate(X), np.concatenate(y)


def is_unsplittable(X) -> bool:
    splittable_list = get_splittable_features(X)

    return len(splittable_list) == 0


def select_features(X, count=2) -> NDArray:
    available_features = get_splittable_features(X)

    count = min(count, len(available_features))

    selected_features = np.random.choice(
        available_features, size=count, replace=False
    )

    return selected_features


def predict_nearest_center(x, centers) -> int:
    distances = []
    for center in centers:
        distance = np.linalg.norm(x - center)
        distances.append(distance)

    return int(np.argmin(distances))


def nearest_center_accuracy(X, y, centers) -> float:
    correct_predictions = 0

    for measurement, label in zip(X, y):
        prediction = predict_nearest_center(measurement, centers)

        if label == prediction:
            correct_predictions += 1

    return correct_predictions / len(y)


def main():
    centers = np.array([
        [1800, 1500, 1500],
        [1200, 1500, 1500],
        [1500, 1800, 1500],
        [1500, 1200, 1500],
        [1500, 1500, 1800],
        [1500, 1500, 1200]
    ])

    X, y = generate_samples(
        centers,
        samples_per_class=100,
        noise_std=30
    )

    test_X, test_y = generate_samples(
        centers,
        samples_per_class=1000,
        noise_std=30
    )

    forest = build_forest(
        X, y,
        n_trees=10,
        max_depth=4,
        threshold_count=10,
        feature_count=2,
        exhaustive=True
    )

    training_accuracy = forest_accuracy(X, y, forest)
    testing_accuracy = forest_accuracy(test_X, test_y, forest)

    print(f"Training samples: {len(X)}")
    print(f"Testing samples: {len(test_X)}")
    print(f"Number of trees: {len(forest)}")

    print(f"Training accuracy: {training_accuracy:.2%}")
    print(f"Testing accuracy: {testing_accuracy:.2%}")


if __name__ == "__main__":
    main()
