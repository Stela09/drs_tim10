"""Provera keša nakon DELETE /admin/users/<id> u lokalnoj Docker bazi."""
import unittest
from datetime import date
from unittest.mock import patch
from uuid import uuid4

from flask_jwt_extended import create_access_token
from sqlalchemy.exc import IntegrityError

from app import app
from locations import authors, cache
from models import Favorite, Location, Rating, User, db


class AdminCacheTests(unittest.TestCase):
    def setUp(self):
        self.client = app.test_client()
        self.redis = app.extensions["redis_client"]
        prefix = "test:" + uuid4().hex + ":"
        self.keys = [prefix + "popular", prefix + "authors"]
        # Izoluj privremene ključeve i u rutama koje čitaju i u funkciji koja briše.
        for module in (cache, authors):
            self.enterContext(patch.multiple(
                module, POPULAR_LOCATIONS_KEY=self.keys[0], TOP_AUTHORS_KEY=self.keys[1]))
        self.enterContext(patch.object(authors, "TOP_LIMIT", 1000))
        self.addCleanup(self.redis.delete, *self.keys)

        with app.app_context():
            users = [User(first_name="Test", last_name="Cache", role=role,
                          email=uuid4().hex + "@example.invalid", password_hash="test",
                          date_of_birth=date(2000, 1, 1), gender="test", country="Srbija",
                          street="Test", house_number="1")
                     for role in ("admin", "author", "fisherman")]
            db.session.add_all(users)
            db.session.flush()
            self.admin, self.author, self.angler = [u.id for u in users]
            location = Location(author_id=self.author, name=prefix, latitude=45, longitude=19,
                                water_type="river", target_fish=["Som"], season="Leto",
                                time_of_day="Jutro", recommended_duration_hours=2,
                                difficulty="beginner", recommended_anglers=1,
                                equipment="Štap", technique="Plovak")
            db.session.add(location)
            db.session.flush()
            self.location = location.id
            pair = dict(location_id=self.location, user_id=self.angler)
            db.session.add_all([Rating(value=5, **pair), Favorite(**pair)])
            token = create_access_token(identity=str(self.admin))
            self.headers = {"Authorization": "Bearer " + token}
            db.session.commit()
            self.addCleanup(self.cleanup_users)
        popular, top = self.load_lists()
        self.assertIn(self.location, [item["id"] for item in popular])
        self.assertIn(self.author, [item["id"] for item in top])

    def cleanup_users(self):
        with app.app_context():
            ids = [self.admin, self.author, self.angler]
            db.session.execute(db.delete(User).where(User.id.in_(ids)))
            db.session.commit()

    def load_lists(self):
        results = []
        for path in ("/locations/popular", "/authors/top"):
            response = self.client.get(path, headers=self.headers)
            self.assertEqual(response.status_code, 200)
            results.append(response.get_json())
        self.assertEqual(self.redis.exists(*self.keys), 2)
        return results

    def delete(self, user_id):
        return self.client.delete(f"/admin/users/{user_id}", headers=self.headers).status_code

    def check_success(self, user_id):
        self.assertEqual(self.delete(user_id), 200)
        self.assertEqual(self.redis.exists(*self.keys), 0)
        popular, top = self.load_lists()
        self.assertNotIn(self.location, [item["id"] for item in popular])
        self.assertNotIn(self.author, [item["id"] for item in top])

    def test_author(self):
        self.check_success(self.author)

    def test_fisherman(self):
        self.check_success(self.angler)

    def test_admin_forbidden(self):
        self.assertEqual(self.delete(self.admin), 403)
        self.assertEqual(self.redis.exists(*self.keys), 2)

    def test_rollback(self):
        with patch.object(db.session, "commit", side_effect=IntegrityError("", {}, Exception())):
            self.assertEqual(self.delete(self.author), 409)
        self.assertEqual(self.redis.exists(*self.keys), 2)


if __name__ == "__main__":
    unittest.main()
