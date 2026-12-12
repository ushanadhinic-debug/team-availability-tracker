import os
import shutil
import subprocess
import sys
import tempfile
import threading
import unittest

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT)
import app as team_app  # noqa: E402


class ApiTests(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.db = os.path.join(self.tmp.name, "test.db")
        self.client = self.make_client()

    def tearDown(self):
        self.tmp.cleanup()

    def make_client(self):
        return team_app.create_app({"DATABASE": self.db}).test_client()

    def members(self, client=None):
        return (client or self.client).get("/members").get_json()

    def patch(self, member_id, body, client=None):
        return (client or self.client).patch("/members/%s" % member_id, json=body)

    # ---- data ----
    def test_home_page_loads(self):
        self.assertEqual(self.client.get("/").status_code, 200)

    def test_seeded_with_5_to_8_members(self):
        items = self.members()
        self.assertTrue(5 <= len(items) <= 8)
        self.assertTrue(any(m["available"] for m in items))
        self.assertTrue(any(not m["available"] for m in items))

    def test_member_shape_and_boolean_type(self):
        for m in self.members():
            self.assertEqual(set(m), {"id", "name", "role", "available"})
            self.assertIsInstance(m["available"], bool)

    def test_members_are_not_duplicated_on_restart(self):
        count = len(self.members())
        self.assertEqual(len(self.members(self.make_client())), count)

    # ---- PATCH ----
    def test_set_unavailable_then_available(self):
        target = next(m for m in self.members() if m["available"])
        res = self.patch(target["id"], {"available": False})
        self.assertEqual(res.status_code, 200)
        self.assertFalse(res.get_json()["available"])
        res = self.patch(target["id"], {"available": True})
        self.assertTrue(res.get_json()["available"])

    def test_change_is_saved_and_survives_restart(self):
        target = next(m for m in self.members() if m["available"])
        self.patch(target["id"], {"available": False})
        after = next(m for m in self.members(self.make_client()) if m["id"] == target["id"])
        self.assertFalse(after["available"])

    def test_patch_sets_value_so_repeating_it_is_safe(self):
        target = self.members()[0]
        for _ in range(3):
            self.patch(target["id"], {"available": False})
        self.assertFalse(next(m for m in self.members() if m["id"] == target["id"])["available"])

    def test_other_members_are_untouched(self):
        before = self.members()
        target = before[0]
        self.patch(target["id"], {"available": not target["available"]})
        after = self.members()
        self.assertEqual(before[1:], after[1:])

    def test_unknown_member_returns_404(self):
        res = self.patch(9999, {"available": True})
        self.assertEqual(res.status_code, 404)
        self.assertIn("error", res.get_json())

    def test_non_numeric_id_returns_404_json(self):
        res = self.client.patch("/members/abc", json={"available": True})
        self.assertEqual(res.status_code, 404)
        self.assertIn("error", res.get_json())

    def test_invalid_bodies_return_400_and_change_nothing(self):
        before = self.members()
        target_id = before[0]["id"]
        bad_bodies = [{}, {"available": "true"}, {"available": 1}, {"available": 0},
                      {"available": None}, {"other": True}, [True]]
        for body in bad_bodies:
            res = self.patch(target_id, body)
            self.assertEqual(res.status_code, 400, body)
            self.assertIn("error", res.get_json())
        res = self.client.patch("/members/%d" % target_id, data="not json")
        self.assertEqual(res.status_code, 400)
        self.assertEqual(self.members(), before)

    def test_wrong_methods(self):
        self.assertEqual(self.client.post("/members").status_code, 405)
        self.assertEqual(self.client.put("/members/1", json={"available": True}).status_code, 405)
        self.assertEqual(self.client.delete("/members/1").status_code, 405)

    def test_parallel_updates_do_not_corrupt_data(self):
        target_id = self.members()[0]["id"]

        def worker(value):
            client = self.make_client()
            for _ in range(10):
                self.patch(target_id, {"available": value}, client)

        threads = [threading.Thread(target=worker, args=(i % 2 == 0,)) for i in range(6)]
        for t in threads:
            t.start()
        for t in threads:
            t.join()
        final = next(m for m in self.members() if m["id"] == target_id)
        self.assertIsInstance(final["available"], bool)
        self.assertEqual(len(self.members()), 8)

    # ---- safety ----
    def test_security_headers(self):
        res = self.client.get("/")
        self.assertIn("default-src 'self'", res.headers["Content-Security-Policy"])
        self.assertEqual(res.headers["X-Content-Type-Options"], "nosniff")

    def test_page_has_no_inline_scripts_or_styles(self):
        html = self.client.get("/").get_data(as_text=True)
        self.assertNotIn("onclick=", html)
        self.assertNotIn("<script>", html)
        self.assertNotIn("<style", html)
        self.assertNotIn("style=", html)

    def test_page_is_mobile_friendly(self):
        html = self.client.get("/").get_data(as_text=True)
        self.assertIn('name="viewport"', html)


NODE_SCRIPT = r"""
const assert = require('assert');
const L = require('./static/app.js');
const team = () => [
  {id: 1, name: 'Priya Nair', role: 'Frontend Developer', available: true},
  {id: 2, name: 'Sneha Iyer', role: 'UI/UX Designer', available: false},
  {id: 3, name: 'Vikram Singh', role: 'Tech Lead', available: true},
];
(async () => {
  assert.strictEqual(L.initials('Priya Nair'), 'PN');
  assert.strictEqual(L.initials('  madonna '), 'M');
  assert.strictEqual(L.initials(''), '?');

  const s = L.summarize(team());
  assert.deepStrictEqual([s.total, s.available, s.unavailable, s.percent], [3, 2, 1, 67]);
  assert.strictEqual(L.summarize([]).percent, 0);

  assert.strictEqual(L.filterMembers(team(), 'available', '').length, 2);
  assert.strictEqual(L.filterMembers(team(), 'unavailable', '').length, 1);
  assert.strictEqual(L.filterMembers(team(), 'all', 'LEAD')[0].id, 3);
  assert.strictEqual(L.filterMembers(team(), 'available', 'sneha').length, 0);

  // server confirms -> state changes
  let list = team();
  let r = await L.confirmToggle(list, 2, true, async (id, v) => ({id, available: v}));
  assert.strictEqual(r.ok, true);
  assert.strictEqual(list[1].available, true);

  // server says no -> state is NOT changed
  list = team();
  r = await L.confirmToggle(list, 1, false, async () => { throw new Error('boom'); });
  assert.strictEqual(r.ok, false);
  assert.strictEqual(r.error.message, 'boom');
  assert.deepStrictEqual(list, team());

  // the server's answer wins over what was asked for
  list = team();
  r = await L.confirmToggle(list, 1, false, async (id) => ({id, available: true}));
  assert.strictEqual(list[0].available, true);
  console.log('frontend logic OK');
})().catch(e => { console.error(e); process.exit(1); });
"""


class FrontendLogicTests(unittest.TestCase):
    @unittest.skipUnless(shutil.which("node"), "Node.js is not installed")
    def test_toggle_logic(self):
        result = subprocess.run(["node", "-e", NODE_SCRIPT], cwd=ROOT,
                                capture_output=True, text=True, timeout=30)
        self.assertEqual(result.returncode, 0, result.stdout + result.stderr)


if __name__ == "__main__":
    unittest.main()
