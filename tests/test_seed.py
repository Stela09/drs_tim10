"""Provera demo podataka u PostgreSQL-u odmah nakon python seed.py."""
import unittest
from collections import Counter

from app import app
from models import Catch, Comment, Favorite, Location, Rating, User, db
from seed import address, places, populate


class SeedTests(unittest.TestCase):
    def test_demo_and_repeat(self):
        with app.app_context():
            try:
                emails = [address("admin", 1)]
                emails += [address("autor", n) for n in range(1, 7)]
                emails += [address("ribolovac", n) for n in range(1, 11)]
                accounts = db.session.scalars(db.select(User).where(User.email.in_(emails))).all()
                self.assertEqual(len(accounts), 17, "Prvo pokreni seed.py")
                users = {user.email: user for user in accounts}
                passwords = {u.id: u.password_hash for u in accounts}
                location_ids = set()
                for n, data in places():
                    author = users[address("autor", n)]
                    self.assertEqual(author.role, "author")
                    location_ids.add(db.session.scalars(db.select(Location.id).filter_by(
                        author_id=author.id, name=data["name"])).one())
                self.assertEqual(len(location_ids), 15)
                visitor_ids = [users[address("ribolovac", n)].id for n in range(1, 11)]
                for model, expected in [(Rating, 60), (Favorite, 36), (Comment, 15), (Catch, 30)]:
                    rows = db.session.scalars(db.select(model).where(
                        model.location_id.in_(location_ids), model.user_id.in_(visitor_ids))).all()
                    self.assertGreaterEqual(len(rows), expected, model.__name__)
                    if model is Catch:
                        self.assertGreaterEqual(Counter(c.species for c in rows)["Šaran"], 8)

                counts, credentials = populate()
                self.assertFalse(any(counts.values()), "Ponovljeni seed je dodao podatke.")
                self.assertFalse(credentials)
                db.session.expire_all()
                self.assertTrue(all(u.password_hash == passwords[u.id] for u in accounts))
            finally:
                db.session.rollback()


if __name__ == "__main__":
    unittest.main()
