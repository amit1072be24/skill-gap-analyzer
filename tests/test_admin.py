"""Run with:  python -m unittest discover tests"""
import json
import unittest

from app.stats import dashboard_stats
from core import matcher
from core.matcher import analyze
from core.skill_extractor import extract_skills
from demodata import add_demo_students, remove_demo_students
from promote import set_role
from tests.helpers import isolate_data, login, make_app, post, register


def data_file(name):
    with open(matcher.DATA / name, encoding="utf-8") as f:
        return json.load(f)


class AdminTestCase(unittest.TestCase):
    def setUp(self):
        isolate_data(self)
        self.app = make_app()
        self.admin = self.app.test_client()
        register(self.admin, name="Admin", email="admin@example.com")
        set_role(self.app, "admin@example.com", "admin")
        login(self.admin, email="admin@example.com")
        self.student = self.app.test_client()
        register(self.student, name="Stu", email="stu@example.com")
        login(self.student, email="stu@example.com")


class TestAccess(AdminTestCase):
    def test_guest_is_sent_to_login(self):
        r = self.app.test_client().get("/admin/")
        self.assertEqual(r.status_code, 302)
        self.assertIn("/login", r.headers["Location"])

    def test_student_gets_403_everywhere(self):
        for url in ["/admin/", "/admin/dashboard", "/admin/skills", "/admin/companies"]:
            self.assertEqual(self.student.get(url).status_code, 403, url)

    def test_student_cannot_change_data(self):
        before = data_file("skills.json")
        r = post(self.student, "/admin/skills/add", {"name": "rust", "category": "Programming"})
        self.assertEqual(r.status_code, 403)
        self.assertEqual(data_file("skills.json"), before)

    def test_admin_can_open_every_page(self):
        for url in ["/admin/", "/admin/dashboard", "/admin/skills", "/admin/companies",
                    "/admin/company?name=Startup", "/admin/resource?skill=python"]:
            self.assertEqual(self.admin.get(url).status_code, 200, url)

    def test_admin_link_only_shown_to_admins(self):
        self.assertIn(b">Admin</a>", self.admin.get("/").data)
        self.assertNotIn(b">Admin</a>", self.student.get("/").data)

    def test_post_without_csrf_rejected(self):
        r = self.admin.post("/admin/skills/add", data={"name": "rust", "category": "Programming"})
        self.assertEqual(r.status_code, 400)

    def test_set_role(self):
        self.assertTrue(set_role(self.app, "stu@example.com", "admin"))
        self.assertFalse(set_role(self.app, "nobody@example.com", "admin"))


class TestSkills(AdminTestCase):
    def test_add_skill_is_saved_and_detected(self):
        r = post(self.admin, "/admin/skills/add", {"name": "Rust", "category": "Programming",
                 "learn": "The Rust Book", "practice": "Exercism", "weeks": "6"})
        self.assertEqual(r.status_code, 302)
        self.assertIn("rust", data_file("skills.json")["Programming"])
        self.assertEqual(data_file("resources.json")["rust"]["weeks"], 6)
        self.assertIn("rust", extract_skills("I write Rust every day"))
        self.assertTrue((matcher.DATA / "skills.json.bak").exists())

    def test_bad_input_is_rejected_and_nothing_changes(self):
        before = data_file("skills.json")
        for form in [{"name": "<script>alert(1)</script>", "category": "Programming"},
                     {"name": "python", "category": "Programming"},          # duplicate
                     {"name": "zig", "category": "No such category"},
                     {"name": "zig", "category": "Programming", "learn": "x", "weeks": "99"}]:
            r = post(self.admin, "/admin/skills/add", form, follow_redirects=True)
            self.assertIn(b'class="notice error"', r.data, form)
        self.assertEqual(data_file("skills.json"), before)

    def test_cannot_delete_a_skill_that_a_company_needs(self):
        r = post(self.admin, "/admin/skills/delete", {"skill": "python"}, follow_redirects=True)
        self.assertIn(b"Cannot delete", r.data)
        self.assertIn("python", data_file("skills.json")["Programming"])

    def test_can_delete_an_unused_skill(self):
        post(self.admin, "/admin/skills/add", {"name": "zig", "category": "Programming", "weeks": ""})
        post(self.admin, "/admin/skills/delete", {"skill": "zig"})
        self.assertNotIn("zig", data_file("skills.json")["Programming"])

    def test_edit_resource(self):
        r = post(self.admin, "/admin/resource", {"skill": "git", "learn": "Pro Git", "practice": "GitHub", "weeks": "2"})
        self.assertEqual(r.status_code, 302)
        self.assertEqual(data_file("resources.json")["git"]["weeks"], 2)
        r = post(self.admin, "/admin/resource", {"skill": "git", "weeks": "0"}, follow_redirects=True)
        self.assertIn(b"Weeks must be", r.data)

    def test_unknown_resource_skill_is_404(self):
        self.assertEqual(self.admin.get("/admin/resource?skill=nope").status_code, 404)


class TestCompanies(AdminTestCase):
    def edit(self, **form):
        data = {"name": "Startup", "examples": "Acme", "skill": ["git"], "weight": ["5"]}
        data.update(form)
        return post(self.admin, "/admin/company", data, follow_redirects=True)

    def test_new_weights_change_the_match_score(self):
        self.edit()
        self.assertEqual(data_file("company_types.json")["Startup"]["skills"], {"git": 5})
        ranking = {r["company_type"]: r["score"] for r in analyze({"git"})["ranking"]}
        self.assertEqual(ranking["Startup"], 100.0)

    def test_examples_saved(self):
        self.edit(examples="Acme, Globex")
        self.assertEqual(data_file("company_types.json")["Startup"]["examples"], ["Acme", "Globex"])

    def test_add_and_remove_skills_in_one_save(self):
        self.edit(skill=["git", "docker"], weight=["3", "4"], remove=["docker"], new_skill="aws", new_weight="2")
        self.assertEqual(data_file("company_types.json")["Startup"]["skills"], {"git": 3, "aws": 2})

    def test_invalid_edits_change_nothing(self):
        before = data_file("company_types.json")
        for form in [{"weight": ["9"]}, {"weight": ["abc"]}, {"remove": ["git"]},
                     {"skill": ["made-up-skill"]}, {"examples": ",".join(f"c{i}" for i in range(9))}]:
            r = self.edit(**form)
            self.assertIn(b'class="notice error"', r.data, form)
        self.assertEqual(data_file("company_types.json"), before)

    def test_create_and_delete_company(self):
        r = post(self.admin, "/admin/company/new", {"name": "Fintech", "skill": "sql", "weight": "4"})
        self.assertEqual(r.status_code, 302)
        self.assertEqual(data_file("company_types.json")["Fintech"]["skills"], {"sql": 4})
        post(self.admin, "/admin/company/delete", {"name": "Fintech"})
        self.assertNotIn("Fintech", data_file("company_types.json"))

    def test_duplicate_or_bad_company_name_rejected(self):
        for name in ["startup", "<b>x</b>", ""]:
            r = post(self.admin, "/admin/company/new", {"name": name, "skill": "sql", "weight": "3"},
                     follow_redirects=True)
            self.assertIn(b'class="notice error"', r.data, name)

    def test_last_company_type_cannot_be_deleted(self):
        for name in list(data_file("company_types.json")):
            post(self.admin, "/admin/company/delete", {"name": name})
        self.assertEqual(len(data_file("company_types.json")), 1)

    def test_changes_are_written_to_the_audit_log(self):
        post(self.admin, "/admin/skills/add", {"name": "zig", "category": "Programming"})
        page = self.admin.get("/admin/")
        self.assertIn(b"Added skill", page.data)
        self.assertIn(b"zig", page.data)


class TestDashboard(AdminTestCase):
    def test_needs_enough_students(self):
        self.assertIn(b"Not enough data yet", self.admin.get("/admin/dashboard").data)

    def test_dashboard_with_demo_students(self):
        self.assertEqual(add_demo_students(self.app, count=10), 10)
        page = self.admin.get("/admin/dashboard")
        self.assertEqual(page.status_code, 200)
        self.assertIn(b"Most common missing skills", page.data)
        self.assertNotIn(b"demo.local", page.data)          # no individual details shown

    def test_numbers_add_up(self):
        add_demo_students(self.app, count=12)
        with self.app.app_context():
            stats = dashboard_stats(3)
        self.assertTrue(stats["enough"])
        self.assertEqual(stats["analysed"], 12)
        self.assertEqual(sum(c for _, c in stats["best_fit"]), 12)
        self.assertEqual(sum(c for _, c in stats["buckets"]), 12)
        self.assertTrue(all(0 <= p <= 100 for _, _, p in stats["top_missing"]))
        self.assertGreaterEqual(stats["analyses"], 12)

    def test_admin_own_analysis_is_not_counted(self):
        post(self.admin, "/analyze", {"resume_text": "TECHNICAL SKILLS\nPython, Java, SQL, Git\n"})
        add_demo_students(self.app, count=5)
        with self.app.app_context():
            self.assertEqual(dashboard_stats(3)["analysed"], 5)

    def test_remove_demo_students(self):
        add_demo_students(self.app, count=5)
        self.assertEqual(remove_demo_students(self.app), 5)
        with self.app.app_context():
            self.assertFalse(dashboard_stats(3)["enough"])


if __name__ == "__main__":
    unittest.main()