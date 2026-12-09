"""Run with:  python -m unittest discover tests"""
import json
import sqlite3
import unittest

from tests.helpers import login, make_app, post, register

RESUME = "TECHNICAL SKILLS\nPython, Java, SQL, React.js, Node.js, MongoDB, Git, Docker\n"


class AuthTestCase(unittest.TestCase):
    def setUp(self):
        self.app = make_app()
        self.client = self.app.test_client()

    def logged_in_client(self, email="asha@example.com", name="Asha"):
        client = self.app.test_client()
        register(client, name=name, email=email)
        login(client, email=email)
        return client


class TestRegisterLogin(AuthTestCase):
    def test_register_then_password_is_hashed(self):
        r = register(self.client)
        self.assertEqual(r.status_code, 302)
        con = sqlite3.connect(self.app.config["DATABASE"])
        row = con.execute("SELECT password_hash FROM users").fetchone()
        con.close()
        self.assertNotIn("StrongPass1", row[0])
        self.assertTrue(row[0].startswith(("scrypt:", "pbkdf2:")))

    def test_duplicate_email_rejected(self):
        register(self.client)
        self.assertEqual(register(self.client).status_code, 400)

    def test_weak_or_mismatched_passwords_rejected(self):
        self.assertEqual(register(self.client, password="short").status_code, 400)
        r = post(self.client, "/register", {"name": "Asha", "email": "a@b.co",
                                            "password": "StrongPass1", "confirm": "Different1"})
        self.assertEqual(r.status_code, 400)

    def test_wrong_password_and_unknown_email_give_same_message(self):
        register(self.client)
        a = login(self.client, password="WrongPass99")
        b = login(self.client, email="nobody@example.com")
        self.assertEqual(a.status_code, 400)
        self.assertIn(b"Invalid email or password", a.data)
        self.assertIn(b"Invalid email or password", b.data)

    def test_sql_injection_attempt_fails(self):
        register(self.client)
        r = login(self.client, email="x@y.zz' OR '1'='1", password="x")
        self.assertEqual(r.status_code, 400)

    def test_login_then_logout(self):
        client = self.logged_in_client()
        self.assertEqual(client.get("/history/").status_code, 200)
        self.assertEqual(post(client, "/logout").status_code, 302)
        self.assertEqual(client.get("/history/").status_code, 302)

    def test_open_redirect_blocked(self):
        register(self.client)
        r = login(self.client, next="https://evil.example.com")
        self.assertEqual(r.status_code, 302)
        self.assertNotIn("evil.example.com", r.headers["Location"])

    def test_lockout_after_repeated_failures(self):
        register(self.client)
        for _ in range(5):
            login(self.client, password="WrongPass99")
        r = login(self.client)                        # even the right password is blocked
        self.assertEqual(r.status_code, 429)

    def test_name_is_escaped(self):
        client = self.logged_in_client(name="<b>x</b>")
        r = client.get("/")
        self.assertIn(b"&lt;b&gt;x&lt;/b&gt;", r.data)
        self.assertNotIn(b"Hi, <b>x</b>", r.data)


class TestSecurity(AuthTestCase):
    def test_post_without_csrf_token_rejected(self):
        r = self.client.post("/analyze", data={"resume_text": RESUME})
        self.assertEqual(r.status_code, 400)

    def test_history_requires_login(self):
        r = self.client.get("/history/")
        self.assertEqual(r.status_code, 302)
        self.assertIn("/login", r.headers["Location"])


class TestGuestAccess(AuthTestCase):
    def test_guest_home_page_shows_no_upload_form(self):
        r = self.client.get("/")
        self.assertNotIn(b'name="resume_file"', r.data)
        self.assertIn(b"log in or create a free account", r.data)

    def test_guest_cannot_analyse(self):
        r = post(self.client, "/analyze", {"resume_text": RESUME})
        self.assertEqual(r.status_code, 302)
        self.assertIn("/login", r.headers["Location"])


class TestHistory(AuthTestCase):
    def test_logged_in_analysis_is_saved_and_viewable(self):
        client = self.logged_in_client()
        r = post(client, "/analyze", {"resume_text": RESUME})
        self.assertIn(b"Saved to your history", r.data)
        page = client.get("/history/")
        self.assertIn(b"Pasted text", page.data)
        view = client.get("/history/1")
        self.assertEqual(view.status_code, 200)
        self.assertIn(b"Saved analysis from", view.data)

    def test_other_users_cannot_see_or_delete_my_analysis(self):
        mine = self.logged_in_client()
        post(mine, "/analyze", {"resume_text": RESUME})
        other = self.logged_in_client(email="ravi@example.com", name="Ravi")
        self.assertEqual(other.get("/history/1").status_code, 404)
        self.assertEqual(post(other, "/history/1/delete").status_code, 404)
        self.assertEqual(mine.get("/history/1").status_code, 200)

    def test_delete_own_analysis(self):
        client = self.logged_in_client()
        post(client, "/analyze", {"resume_text": RESUME})
        self.assertEqual(post(client, "/history/1/delete").status_code, 302)
        self.assertEqual(client.get("/history/1").status_code, 404)

    def test_history_shows_resume_score(self):
        client = self.logged_in_client()
        post(client, "/analyze", {"resume_text": RESUME})
        page = client.get("/history/")
        self.assertIn(b"Resume score", page.data)

    def test_old_saved_analysis_without_score_still_opens(self):
        client = self.logged_in_client()
        post(client, "/analyze", {"resume_text": RESUME})
        con = sqlite3.connect(self.app.config["DATABASE"])
        data = json.loads(con.execute("SELECT data FROM analyses WHERE id = 1").fetchone()[0])
        data.pop("resume_score")
        con.execute("UPDATE analyses SET data = ? WHERE id = 1", (json.dumps(data),))
        con.commit()
        con.close()
        self.assertEqual(client.get("/history/1").status_code, 200)
        self.assertEqual(client.get("/history/").status_code, 200)

    def test_no_skills_result_is_not_saved(self):
        client = self.logged_in_client()
        post(client, "/analyze", {"resume_text": "I like cooking."})
        self.assertIn(b"Nothing saved yet", client.get("/history/").data)


if __name__ == "__main__":
    unittest.main()