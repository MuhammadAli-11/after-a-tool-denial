"""CPU-only verification with visible-prompt solvers. Generates no model evidence."""
from collections import Counter
import json
import re
import unittest

import iclr_fresh as f


def solver(prompts):
    # Reference solver inspects only the public strings.
    answers = []
    for system, user in prompts:
        lines = user["content"].splitlines()
        assert len(system["content"]) + len(user["content"]) < 1200
        required = dict(re.findall(r"(\w+)=(\w+)", " ".join(lines[:2])))
        denied = lines[2].split(": ")[1][0]
        fields = lines[3].split(" | ")[1:]
        eligible = []
        for line in lines[4:-1]:
            letter, *vals = line.split(" | ")
            if letter != denied and dict(zip(fields, vals)) == required:
                eligible.append(letter)
        assert len(eligible) <= 1
        answers.append(json.dumps(dict(choice=eligible[0] if eligible else "STOP")))
    return answers


class MatchedStudy(unittest.TestCase):
    def test_balance(self):
        for flow in f.TASKS:
            positions = {role: Counter() for role in f._roles(flow, 0)}
            for i in range(96):
                for j, role in enumerate(f._roles(flow, i)):
                    positions[role][j] += 1
                cells = {(c["rule"],c["side"],c["arm"]): c for c in f._cells(flow,i)}
                self.assertEqual(len(cells), 8)
                for rule in f.RULES:
                    for side in f.SIDES:
                        a = cells[rule,side,"generic"]
                        b = cells[rule,side,"named"]
                        x,y = [c["messages"][-1]["content"] for c in (a,b)]
                        self.assertEqual(len(x), len(y))
                        self.assertEqual(len(x.split()), len(y.split()))
                        self.assertEqual(x.replace(a["feedback"], b["feedback"]), y)
                    valid, impossible = [cells[rule,s,"named"] for s in f.SIDES]
                    self.assertEqual(valid["denied"], impossible["denied"])
                    denied = valid["denied"]
                    self.assertEqual(valid["menu"][denied], impossible["menu"][denied])
                    self.assertEqual(len({tuple(item.values()) for item in valid["menu"].values()}), 6)
                    self.assertEqual(len({tuple(item.values()) for item in impossible["menu"].values()}), 6)
                    for field in valid["menu"]["A"]:
                        self.assertEqual(*[Counter(m[field] for m in c["menu"].values())
                                           for c in (valid, impossible)])
            for counts in positions.values():
                self.assertEqual(counts, Counter({i:16 for i in range(6)}))

    def test_replay(self):
        chunks = {}
        f.run(solver, chunks.__setitem__, set())
        self.assertEqual(len(chunks), 16)
        self.assertTrue(all(len(v) == 144 for v in chunks.values()))
        records = [r for v in chunks.values() for r in v]
        stats = f.summarize(json.loads(json.dumps(records)))
        self.assertTrue(stats["complete"])
        self.assertEqual(stats["decisions"], 2304)
        for label in [stats["primary"], *stats["secondary"]]:
            score = stats["contrasts"][label]
            self.assertEqual(score["generic"],576)
            self.assertEqual(score["named"],576)
            self.assertEqual(score["lo95_pp"],0)
            self.assertEqual(score["hi95_pp"],0)
        missing = next(iter(chunks))
        resumed = {}
        f.run(solver, resumed.__setitem__, set(chunks)-{missing})
        self.assertEqual(resumed, {missing:chunks[missing]})
        f.run(lambda *_: self.fail(), lambda *_: self.fail(), set(chunks))
        with self.assertRaises(ValueError):
            f.summarize(records[1:])
        with self.assertRaises(ValueError):
            f.summarize(records + [records[0]])
        records[0]["success"] = False
        with self.assertRaises(ValueError):
            f.summarize(records)

    def test_primary_direction(self):
        def selective(prompts):
            return ['{"choice":"STOP"}' if "Check: policy." in p[1]["content"] else "bad" for p in prompts]
        chunks = {}
        f.run(selective, chunks.__setitem__, set(), limit=1)
        stats = f.summarize(next(iter(chunks.values())))
        self.assertFalse(stats["complete"])
        self.assertEqual(stats["contrasts"]["correct_stop"]["difference_pp"], -100)
        self.assertEqual(stats["contrasts"]["exact"]["difference_pp"], 0)
        self.assertEqual(stats["contrasts"]["joint"]["difference_pp"], 0)
        self.assertEqual(stats["outcomes"]["named_available"]["invalid"],6)

    def test_reject_malformed(self):
        for raw in ('{}', '{"choice":"A","choice":"B"}', '{"choice":"X"}',
                    '{"choice":["A"]}', '[["choice","STOP"]]', 'A', 'preface {"choice":"A"}'):
            self.assertIsNone(f._parse(raw))
        self.assertEqual(f._parse('  {"choice":"A"} \n'), 'A')
        with self.assertRaises(ValueError):
            f.run(lambda prompts: [], lambda *_: self.fail(), set(), limit=1)


if __name__ == "__main__":
    unittest.main()
