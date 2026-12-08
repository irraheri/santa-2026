import csv
import ast
from pathlib import Path
from typing import List
from tqdm import tqdm

class Puzzle:
    def __init__(self, scored_id: str, csv_path: str | Path = "puzzles.csv"):
        self.id: str = scored_id
        self.starting_values: List[int] = []
        self.targets: List[int] = []
        self.value_limit: int = 0
        self.registers: int = 0

        self._load(csv_path)

    def _load(self, csv_path: str | Path) -> None:
        with open(csv_path, newline="", encoding="utf-8") as f:
            reader = csv.DictReader(f)
            for row in reader:
                if row["id"] == self.id:
                    self.starting_values = ast.literal_eval(row["starting_values"])
                    self.targets = ast.literal_eval(row["targets"])
                    self.value_limit = int(row["value_limit"])
                    self.registers = int(row["registers"])
                    return
        raise ValueError(f"id '{self.id}' introuvable dans {csv_path}")

    def __repr__(self) -> str:
        return (
            f"Scored(id={self.id!r}, "
            f"starting_values={len(self.starting_values)} valeurs, "
            f"targets={len(self.targets)} valeurs, "
            f"value_limit={self.value_limit}, "
            f"registers={self.registers})"
        )


def all_puzzles():
    result = []
    for i in tqdm(range(1, 1001), desc='creating all_puzzles'):
        zer_numb = 4 - len(str(i))
        result.append(Puzzle('scored_' + zer_numb * '0' + str(i)))
    return result
