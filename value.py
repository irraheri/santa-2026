from typing import Any
from random import random
from math import sqrt


class Factorisation:
    # Cache id -> (objet_référencé, canon) : réf. forte pour empêcher la réutilisation d'id après gc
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
        # itère sur le plus petit pour la perf ; ne garde que les clés communes
        if len(d0) > len(d1):
            d0, d1 = d1, d0
        return {k: min(v, d1[k]) for k, v in d0.items() if k in d1}

    @staticmethod
    def _pool_result(elements):
        """
        Sémantique IDENTIQUE à value_ancien._pool_result :
        - refuse si un élément est un dict d'op != '*'
        - déplie element["el"] pour les dicts, ajoute (element, 1) pour les ints
        - intersection des multiplicités, puis reste de chaque côté
        """
        for element in elements:
            if isinstance(element, dict) and element["op"] != '*':
                return [1], []

        initial_pov = []
        for element in elements:
            if isinstance(element, dict):
                # dépliage : on prend le CONTENU du produit
                initial_pov.append(element["el"])
            else:
                # int : on ajoute l'entier ET un 1 (comme l'ancien, mais SANS le bug extend)
                initial_pov.append([element])
                initial_pov.append([1])

        # intersection des multiplicités
        dicts = [Factorisation._make_dict(p) for p in initial_pov]
        factor = dicts[0]
        for d in dicts[1:]:
            factor = Factorisation._int_fus(factor, d)
            if not factor:
                return [1], []

        if not factor:
            return [1], []

        # reste de chaque pov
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
        """
        Teste les paires dans le MÊME ORDRE que l'ancien (combinations),
        mais mémoïse les paires rejetées via `already_tested`
        (frozenset({id(a), id(b)}) avec réf. fortes dans already_refs).
        """
        elements = input_["el"]
        n = len(elements)
        # précalcul des dicts dépliés une fois par élément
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
                # test rapide d'intersection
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
                # on refait le calcul complet via _pool_result pour GARANTIR
                # la même sémantique que l'ancien (dépliage inclus)
                res = Factorisation._pool_result([elements[i], elements[j]])
                if res[0] != [1]:
                    return [elements[i], elements[j]], res
                already_tested.add(key)
        return None

    @staticmethod
    def factorize(input_):
        if input_["op"] == "+":
            already_tested = set()
            # garder des réf. fortes aux éléments testés pour empêcher
            # la réutilisation d'id pendant la boucle
            already_refs = []
            res = Factorisation._force_pool_result(input_, already_tested)
            while res:
                comb, (factor, val) = res
                ids_comb = {id(c) for c in comb}
                for elem in comb:
                    input_["el"].remove(elem)
                new_factor_node = {"op": "*", "el": factor}
                new_factor_node["el"].append({"op": "+", "el": val})
                input_["el"].append(new_factor_node)

                # invalider uniquement les paires contenant un élément supprimé
                already_tested = {p for p in already_tested
                                  if not (p & ids_comb)}
                # conserver des réf. fortes aux objets encore suivis
                already_refs = [r for r in already_refs if id(r) not in ids_comb]

                res = Factorisation._force_pool_result(input_, already_tested)
        for i in range(len(input_["el"])):
            if isinstance(input_["el"][i], dict):
                Factorisation.factorize(input_["el"][i])


class Value:
    def __init__(self, value: int, p_stop: float = 0.0) -> None:
        self.value = value
        self.p_stop = p_stop
        self.base = None
        self.repr = None
        self.number_of_operations = None

    def _max_power(self, b: int, target: int, left: int) -> int:
        p, cur = 0, left
        while cur * b <= target:
            cur *= b
            p += 1
            if random() < self.p_stop:
                break
        return p

    def _decompose(self) -> None:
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

    def _transform_one(self, repr: dict[str, Any]) -> None:
        for i in range(len(repr["el"])):
            if repr["el"][i] == 1:
                repr["el"][i] = {"op": "//", "el": [self.base[0], self.base[0]]}
            elif isinstance(repr["el"][i], dict):
                self._transform_one(repr["el"][i])

    def _define_number_of_operations(self) -> None:
        self.number_of_operations = 0
        def dive(repr: dict[str, Any]) -> None:
            self.number_of_operations += len(repr["el"]) - 1
            for r in repr["el"]:
                if isinstance(r, dict):
                    dive(r)
        dive(self.repr)

    def define_base(self, base: int) -> None:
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

    def _log_repr(self) -> str:
        all_we_need = ''
        if isinstance(self.repr, int):
            return str(self.repr)
        def helper(op, el):
            nonlocal all_we_need
            for index in range(len(el)):
                if isinstance(el[index], dict):
                    all_we_need += "( "
                    helper(el[index]["op"], el[index]["el"])
                    all_we_need += ") "
                else:
                    all_we_need += str(el[index]) + ' '
                if index != len(el) - 1:
                    all_we_need += op + ' '
        helper(self.repr["op"], self.repr["el"])
        return all_we_need

    def __repr__(self) -> str:
        if self.base is None:
            return "invalid base"
        return self._log_repr()

    @staticmethod
    def _operation_here(el, result):
        value = eval(f"{el['el'][0]} {el['op']} {el['el'][1]}")
        for r in result.keys():
            e = eval(r)
            if eval(f"{e['el'][0]} {e['op']} {e['el'][1]}") == value:
                return r
        return None

    @staticmethod
    def _make_dict(liste):
        result = {}
        for el in liste:
            r = Value._operation_here(el, result)
            if r:
                result[r] += 1
            else:
                result[str(el)] = 1
        return result

    def listing_all_possible_ops(self):
        from itertools import combinations
        result = []
        if isinstance(self.repr, int):
            return {}
        def helper(repr):
            nonlocal result
            all_int = [el for el in repr["el"] if isinstance(el, int)]
            if len(all_int) >= 2:
                for c in combinations(all_int, 2):
                    result.append({"op": repr["op"], "el": list(c)})
            for el in repr["el"]:
                if isinstance(el, dict):
                    helper(el)
        helper(self.repr)
        result = Value._make_dict(result)
        return {k: (-1 + sqrt(1 + 8 * v)) / 2 for k, v in result.items()}

    def exec_op(self, operation):
        from itertools import combinations
        result = eval(f"{operation['el'][0]} {operation['op']} {operation['el'][1]}")
        if isinstance(self.repr, int):
            return
        def try_fuse(container):
            all_int = [el for el in container["el"] if isinstance(el, int)]
            if len(all_int) < 2:
                return False
            for c in combinations(all_int, 2):
                if eval(f"{c[0]} {container['op']} {c[1]}") == result:
                    pair = list(c)
                    if pair in [list(x) for x in combinations(container["el"], 2)]:
                        container["el"].remove(pair[0])
                        container["el"].remove(pair[1])
                        container["el"].append(result)
                        return True
            return False
        def helper(repr):
            for idx in range(len(repr["el"])):
                if isinstance(repr["el"][idx], dict):
                    if try_fuse(repr["el"][idx]):
                        if len(repr["el"][idx]["el"]) == 1:
                            repr["el"][idx] = repr["el"][idx]["el"][0]
            for idx in range(len(repr["el"])):
                if isinstance(repr["el"][idx], dict):
                    helper(repr["el"][idx])
        if try_fuse(self.repr):
            if len(self.repr["el"]) == 1:
                self.repr = self.repr["el"][0]
        else:
            helper(self.repr)
