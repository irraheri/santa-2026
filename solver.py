from typing import Any
from random import random
from math import sqrt
from itertools import combinations
from load_puzzle import Puzzle, all_puzzles
from tqdm import tqdm


# =====================================================================
#  Factorisation
# =====================================================================

class Factorisation:
    # Cache id -> (objet_référencé, canon) : réf. forte pour empêcher
    # la réutilisation d'id après gc.
    _canon_cache = {}

    @staticmethod
    def _canon(el):
        if isinstance(el, dict):
            cid = id(el)
            entry = Factorisation._canon_cache.get(cid)
            if entry is not None and entry[0] is el:
                return entry[1]
            c = ("op", el["op"],
                 tuple(Factorisation._canon(e) for e in el["el"]))
            Factorisation._canon_cache[cid] = (el, c)
            return c
        return ("int", el)

    @staticmethod
    def _from_canon(k):
        if k[0] == "int":
            return k[1]
        return {"op": k[1],
                "el": [Factorisation._from_canon(c) for c in k[2]]}

    @staticmethod
    def _make_dict(liste):
        result = {}
        for el in liste:
            k = Factorisation._canon(el)
            result[k] = result.get(k, 0) + 1
        return result

    @staticmethod
    def _make_list(dico):
        result = []
        for k, v in dico.items():
            el = Factorisation._from_canon(k)
            result += [el] * v
        return result

    @staticmethod
    def _int_fus(d0, d1):
        if len(d0) > len(d1):
            d0, d1 = d1, d0
        return {k: min(v, d1[k]) for k, v in d0.items() if k in d1}

    @staticmethod
    def _pool_result(elements):
        """
        Sémantique IDENTIQUE à value_ancien._pool_result :
        - refuse si un élément est un dict d'op != '*'
        - déplie element["el"] pour les dicts, ajoute [element] et [1] pour les ints
        - intersection des multiplicités, puis reste de chaque côté
        """
        for element in elements:
            if isinstance(element, dict) and element["op"] != '*':
                return [1], []

        initial_pov = []
        for element in elements:
            if isinstance(element, dict):
                initial_pov.append(element["el"])
            else:
                initial_pov.append([element])
                initial_pov.append([1])

        dicts = [Factorisation._make_dict(p) for p in initial_pov]
        factor = dicts[0]
        for d in dicts[1:]:
            factor = Factorisation._int_fus(factor, d)
            if not factor:
                return [1], []

        if not factor:
            return [1], []

        result = []
        for d in dicts:
            res = dict(d)
            for k, v in factor.items():
                nv = res[k] - v
                if nv:
                    res[k] = nv
                else:
                    del res[k]
            lst = Factorisation._make_list(res)
            if not lst:
                result.append(1)
            elif len(lst) == 1:
                result.append(lst[0])
            else:
                result.append({"op": "*", "el": lst})

        factor_list = [f for f in Factorisation._make_list(factor) if f != 1]
        if not factor_list:
            return [1], []
        return factor_list, result

    @staticmethod
    def _force_pool_result(input_, already_tested):
        elements = input_["el"]
        n = len(elements)
        dicts = []
        for e in elements:
            if isinstance(e, dict):
                if e["op"] != '*':
                    dicts.append(None)
                else:
                    dicts.append(Factorisation._make_dict(e["el"]))
            else:
                dicts.append(Factorisation._make_dict([e, 1]))

        for i in range(n):
            if dicts[i] is None:
                continue
            di = dicts[i]
            for j in range(i + 1, n):
                if dicts[j] is None:
                    continue
                key = frozenset((id(elements[i]), id(elements[j])))
                if key in already_tested:
                    continue
                dj = dicts[j]
                if len(di) > len(dj):
                    if not any(k in di for k in dj):
                        already_tested.add(key)
                        continue
                else:
                    if not any(k in dj for k in di):
                        already_tested.add(key)
                        continue
                factor = Factorisation._int_fus(di, dj)
                if not factor:
                    already_tested.add(key)
                    continue
                res = Factorisation._pool_result([elements[i], elements[j]])
                if res[0] != [1]:
                    return [elements[i], elements[j]], res
                already_tested.add(key)
        return None

    @staticmethod
    def factorize(input_):
        if input_["op"] == "+":
            already_tested = set()
            res = Factorisation._force_pool_result(input_, already_tested)
            while res:
                comb, (factor, val) = res
                ids_comb = {id(c) for c in comb}
                for elem in comb:
                    input_["el"].remove(elem)
                new_factor_node = {"op": "*", "el": factor}
                new_factor_node["el"].append({"op": "+", "el": val})
                input_["el"].append(new_factor_node)

                already_tested = {p for p in already_tested
                                  if not (p & ids_comb)}

                res = Factorisation._force_pool_result(input_, already_tested)
        for i in range(len(input_["el"])):
            if isinstance(input_["el"][i], dict):
                Factorisation.factorize(input_["el"][i])


# =====================================================================
#  Value
# =====================================================================

class Value:
    def __init__(self, value: int, p_stop: float = 0.0) -> None:
        self.value = value
        self.p_stop = p_stop
        self.base = None
        self.repr = None
        self.number_of_operations = None

    # ---------- décomposition ----------
    def _max_power(self, b: int, target: int, left: int) -> int:
        p, cur = 0, left
        while cur * b <= target:
            cur *= b
            p += 1
            if random() < self.p_stop:
                break
        return p

    def _decompose(self) -> dict:
        result = {"op": "+", "el": []}
        target = self.value
        while target > 0:
            r = {"op": "*", "el": []}
            left = 1
            for b in self.base:
                p = self._max_power(b, target, left)
                left *= b ** p
                r["el"].extend([b] * p)
            target -= left
            if not r["el"]:
                result["el"].append(1)
            elif len(r["el"]) == 1:
                result["el"].append(r["el"][0])
            else:
                result["el"].append(r)
        return result

    def _transform_one(self, repr: dict) -> None:
        for i in range(len(repr["el"])):
            if repr["el"][i] == 1:
                repr["el"][i] = {"op": "//", "el": [self.base[0], self.base[0]]}
            elif isinstance(repr["el"][i], dict):
                self._transform_one(repr["el"][i])

    def _define_number_of_operations(self) -> None:
        self.number_of_operations = 0
        def dive(repr):
            self.number_of_operations += len(repr["el"]) - 1
            for r in repr["el"]:
                if isinstance(r, dict):
                    dive(r)
        dive(self.repr)

    def define_base(self, base) -> None:
        if 1 in base:
            self.one_in = True
            while 1 in base:
                base.remove(1)
        else:
            self.one_in = False
        self.base = sorted(base, reverse=True)
        self.repr = self._decompose()
        Factorisation.factorize(self.repr)
        if not self.one_in:
            self._transform_one(self.repr)
        self._define_number_of_operations()

    # ---------- affichage ----------
    def _log_repr(self) -> str:
        if isinstance(self.repr, int):
            return str(self.repr)
        parts = []
        def helper(op, el):
            for index in range(len(el)):
                if isinstance(el[index], dict):
                    parts.append("( ")
                    helper(el[index]["op"], el[index]["el"])
                    parts.append(") ")
                else:
                    parts.append(str(el[index]) + ' ')
                if index != len(el) - 1:
                    parts.append(op + ' ')
        helper(self.repr["op"], self.repr["el"])
        return ''.join(parts)

    def __repr__(self) -> str:
        if self.base is None:
            return "invalid base"
        return self._log_repr()

    # ---------- opérations arithmétiques directes (sans eval) ----------
    @staticmethod
    def _apply(op, a, b):
        if op == '+':   return a + b
        if op == '*':   return a * b
        if op == '//':  return a // b
        raise ValueError(op)

    @staticmethod
    def _op_key(op, a, b):
        if op in ('+', '*') and a > b:
            a, b = b, a
        return (op, a, b), Value._apply(op, a, b)

    # ---------- listing rapide : clé = valeur numérique ----------
    def listing_all_possible_ops_fast(self) -> dict:
        if isinstance(self.repr, int):
            return {}
        counts = {}
        def helper(repr):
            all_int = [el for el in repr["el"] if isinstance(el, int)]
            if len(all_int) >= 2:
                op = repr["op"]
                for a, b in combinations(all_int, 2):
                    v = Value._apply(op, a, b)
                    counts[v] = counts.get(v, 0) + 1
            for el in repr["el"]:
                if isinstance(el, dict):
                    helper(el)
        helper(self.repr)
        return {v: (-1 + sqrt(1 + 8 * n)) / 2 for v, n in counts.items()}

    # ---------- listing compatibilité (ancien format, sans eval) ----------
    def listing_all_possible_ops(self) -> dict:
        if isinstance(self.repr, int):
            return {}
        # valeur numérique -> [nb_combinaisons, clé_string_représentative]
        counts = {}
        def helper(repr):
            all_int = [el for el in repr["el"] if isinstance(el, int)]
            if len(all_int) >= 2:
                op = repr["op"]
                for a, b in combinations(all_int, 2):
                    v = Value._apply(op, a, b)          # ← VALEUR, pas (op,a,b)
                    if v in counts:
                        counts[v][0] += 1
                    else:
                        counts[v] = [1, str({"op": op, "el": [a, b]})]
            for el in repr["el"]:
                if isinstance(el, dict):
                    helper(el)
        helper(self.repr)
        return {key: (-1 + sqrt(1 + 8 * nb)) / 2
                for nb, key in counts.values()}

    # ---------- génère les opérations concrètes possibles ----------
    def iter_possible_ops(self):
        if isinstance(self.repr, int):
            return
        seen = set()
        def helper(repr):
            all_int = [el for el in repr["el"] if isinstance(el, int)]
            if len(all_int) >= 2:
                op = repr["op"]
                for a, b in combinations(all_int, 2):
                    v = Value._apply(op, a, b)
                    if v not in seen:
                        seen.add(v)
                        yield {"op": op, "el": [a, b]}
            for el in repr["el"]:
                if isinstance(el, dict):
                    yield from helper(el)
        yield from helper(self.repr)

    # ---------- exécution d'une opération (sans eval) ----------
    def exec_op(self, operation) -> None:
        op, a, b = operation["op"], operation["el"][0], operation["el"][1]
        target = Value._apply(op, a, b)
        if isinstance(self.repr, int):
            return

        def fuse_all(container):
            """Fusionne TOUTES les paires de valeur `target` dans ce nœud."""
            changed = False
            c_op = container["op"]
            while True:
                all_int = [el for el in container["el"] if isinstance(el, int)]
                if len(all_int) < 2:
                    break
                found = False
                for c in combinations(all_int, 2):
                    if Value._apply(c_op, c[0], c[1]) == target:
                        pair = list(c)
                        # vérifier que la paire est bien dans el (au sens liste)
                        if pair in [list(x) for x in combinations(container["el"], 2)]:
                            container["el"].remove(pair[0])
                            container["el"].remove(pair[1])
                            container["el"].append(target)
                            changed = True
                            found = True
                            break
                if not found:
                    break
            return changed

        def helper(repr):
            for idx in range(len(repr["el"])):
                if isinstance(repr["el"][idx], dict):
                    if fuse_all(repr["el"][idx]):
                        if len(repr["el"][idx]["el"]) == 1:
                            repr["el"][idx] = repr["el"][idx]["el"][0]
            for idx in range(len(repr["el"])):
                if isinstance(repr["el"][idx], dict):
                    helper(repr["el"][idx])

        fuse_all(self.repr)
        if len(self.repr["el"]) == 1:
            self.repr = self.repr["el"][0]
            return
        helper(self.repr)


# =====================================================================
#  Solver
# =====================================================================

class Solver:
    def __init__(self, puzzle) -> None:
        self.puzzle = puzzle
        self.values = [Value(target) for target in self.puzzle.targets]
        self._make_base()
        self.actions = []

    def _make_base(self) -> None:
        for v in tqdm(self.values, desc=f"creating base for {self.puzzle.id=}'"):
            v.define_base(self.puzzle.starting_values)

    # ---------- fusion O(n), clé = valeur numérique ----------
    @staticmethod
    def _merge(d0, d1):
        result = dict(d0)
        for v, m in d1.items():
            result[v] = result.get(v, 0) + m
        return result

    @staticmethod
    def _merged(elements):
        result = {}
        for e in elements:
            for v, m in e.items():
                result[v] = result.get(v, 0) + m
        return result

    def _make_point(self) -> None:
        print("="*100)
        print(f"{self.puzzle.id} solution RESEARCH")
        while True:
            if len(self.actions) % 10 == 0:
                print(f"{len(self.actions)=}")
            scorer = {}
            for val in self.values:
                for v, m in val.listing_all_possible_ops_fast().items():
                    scorer[v] = scorer.get(v, 0) + m
            if not scorer:
                break
            best_value = max(scorer, key=scorer.get)
            best_action = None
            for val in self.values:
                for action in val.iter_possible_ops():
                    if Value._apply(action["op"],
                                    action["el"][0],
                                    action["el"][1]) == best_value:
                        best_action = action
                        break
                if best_action is not None:
                    break
            if best_action is None:
                break
            self.actions.append(best_action)
            for val in self.values:
                val.exec_op(best_action)
        print("="*100)
        print()

    def run(self) -> None:
        self._make_point()


# =====================================================================


def estimate_efficiency() -> None:
    import json
    puzzles = all_puzzles()
    try:
        with open("solution.json") as f:
            puzzles_ops = json.load(f)
    except FileNotFoundError:
        puzzles_ops = []
    puzzles_ops_ids = [i["id"] for i in puzzles_ops]
    for puzzle in puzzles:
        if puzzle.id in puzzles_ops_ids:
            continue
        print("="*25, puzzle.id, "="*25)
        solver = Solver(puzzle)
        solver.run()
        print(len(solver.actions), "operations")
        puzzles_ops.append({
            "id": puzzle.id,
            "actions": solver.actions
            })
        print("writing to solution.json")
        with open("solution.json", 'w') as f:
            json.dump(puzzles_ops, f, indent=4)
        print("="*50)
        print()



if __name__ == "__main__":
    estimate_efficiency()
