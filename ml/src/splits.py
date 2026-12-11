from dataclasses import dataclass
from itertools import permutations

from sklearn.model_selection import StratifiedGroupKFold

from ml.src.datasets import DatasetError, Sample


@dataclass(frozen=True, slots=True)
class Split:
    train: list[Sample]
    validation: list[Sample]
    test: list[Sample]


def grouped_split(samples: list[Sample], seed: int) -> Split:
    labels = [sample.label for sample in samples]
    groups = [sample.group for sample in samples]
    groups_per_class = min(
        len({sample.group for sample in samples if sample.label == label})
        for label in ("phishing", "legitimate")
    )
    if groups_per_class < 3:
        raise DatasetError("Se requieren al menos tres grupos independientes por clase.")
    max_folds = min(7, groups_per_class)
    indexes = list(range(len(samples)))
    choices: list[tuple[float, list[int], list[int], list[int]]] = []
    positive_share = labels.count("phishing") / len(samples)
    for count in range(max_folds, 2, -1):
        folds = [fold.tolist() for _, fold in StratifiedGroupKFold(
            n_splits=count, shuffle=True, random_state=seed,
        ).split(indexes, labels, groups)]
        for validation, test in permutations(folds, 2):
            excluded = set(validation) | set(test)
            train = [index for index in indexes if index not in excluded]
            partitions = (train, validation, test)
            if any(len({labels[index] for index in subset}) != 2 for subset in partitions):
                continue
            error = sum(
                abs(len(subset) / len(samples) - target)
                + abs(sum(labels[i] == "phishing" for i in subset) / len(subset) - positive_share)
                for subset, target in zip(partitions, (0.7, 0.15, 0.15), strict=True)
            )
            choices.append((error, train, validation, test))
    if not choices:
        raise DatasetError("No se pudieron separar ambos rótulos en tres particiones por grupos.")
    _, train, validation, test = min(choices, key=lambda choice: choice[0])
    return Split(*([samples[index] for index in subset] for subset in (train, validation, test)))
