import unittest
from datetime import date, timedelta
from unittest.mock import MagicMock, patch

import psycopg2

from app.app import create_app
from app.db import initialize_schema


class EnquiryRouteTests(unittest.TestCase):
    def setUp(self):
        self.app = create_app()
        self.app.config.update(TESTING=True)
        self.client = self.app.test_client()
        self.future_date = date.today() + timedelta(days=10)

    def booking_data(self, **overrides):
        data = {
            "name": "A Guest",
            "email": "guest@example.com",
            "phone": "+91 98765 43210",
            "check_in": self.future_date.isoformat(),
            "check_out": (self.future_date + timedelta(days=2)).isoformat(),
            "guests": "2",
            "room": "deluxe-room",
            "requests": "Late arrival",
        }
        data.update(overrides)
        return data

    @patch("app.db.get_connection")
    def test_schema_initialization_uses_non_destructive_sql(self, get_connection):
        connection = MagicMock()
        get_connection.return_value = connection

        initialize_schema()

        sql = connection.cursor.return_value.__enter__.return_value.execute.call_args.args[0]
        self.assertIn("CREATE TABLE IF NOT EXISTS booking_enquiries", sql)
        self.assertIn("CREATE TABLE IF NOT EXISTS contact_messages", sql)
        self.assertNotIn("DROP TABLE", sql.upper())
        connection.close.assert_called_once()

    @patch("app.app.get_connection")
    def test_health_check_confirms_database_connectivity(self, get_connection):
        connection = MagicMock()
        get_connection.return_value = connection

        response = self.client.get("/health")

        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.json, {"status": "healthy"})
        connection.cursor.return_value.__enter__.return_value.execute.assert_called_once_with(
            "SELECT 1"
        )
        connection.close.assert_called_once()

    @patch("app.app.initialize_schema")
    @patch("app.app.get_connection")
    def test_health_check_initializes_schema_once_when_enabled(
        self, get_connection, initialize_schema
    ):
        with patch.dict("os.environ", {"DB_AUTO_INIT_SCHEMA": "true"}):
            first_response = self.client.get("/health")
            second_response = self.client.get("/health")

        self.assertEqual(first_response.status_code, 200)
        self.assertEqual(second_response.status_code, 200)
        initialize_schema.assert_called_once()
        self.assertEqual(get_connection.call_count, 2)

    @patch(
        "app.app.initialize_schema",
        side_effect=psycopg2.OperationalError,
    )
    def test_health_check_reports_schema_initialization_failure(self, initialize_schema):
        with patch.dict("os.environ", {"DB_AUTO_INIT_SCHEMA": "true"}):
            response = self.client.get("/health")

        self.assertEqual(response.status_code, 503)
        self.assertEqual(response.json, {"status": "unhealthy"})
        initialize_schema.assert_called_once()

    @patch("app.app.get_connection", side_effect=psycopg2.OperationalError)
    def test_health_check_reports_database_failure(self, get_connection):
        response = self.client.get("/health")

        self.assertEqual(response.status_code, 503)
        self.assertEqual(response.json, {"status": "unhealthy"})
        get_connection.assert_called_once()

    def test_metrics_endpoint_exposes_prometheus_metrics(self):
        with patch.dict("os.environ", {"METRICS_ENABLED": "true"}):
            response = self.client.get("/metrics")

        self.assertEqual(response.status_code, 200)
        self.assertIn(b"http_requests_total", response.data)

    def test_metrics_endpoint_is_disabled_by_default(self):
        with patch.dict("os.environ", {"METRICS_ENABLED": "false"}):
            response = self.client.get("/metrics")

        self.assertEqual(response.status_code, 404)

    @patch("app.routes.insert_booking")
    def test_booking_is_saved_and_acknowledged(self, insert_booking):
        response = self.client.post("/booking", data=self.booking_data())

        self.assertEqual(response.status_code, 200)
        self.assertIn(b"Your stay enquiry has been received.", response.data)
        insert_booking.assert_called_once()
        self.assertEqual(insert_booking.call_args.kwargs["room_type"], "Deluxe Room")

    @patch("app.routes.insert_booking")
    def test_invalid_booking_dates_are_rejected(self, insert_booking):
        response = self.client.post(
            "/booking",
            data=self.booking_data(check_out=self.future_date.isoformat()),
        )

        self.assertIn(b"Check-out must be after check-in.", response.data)
        insert_booking.assert_not_called()

    @patch("app.routes.insert_booking")
    def test_past_check_in_is_rejected(self, insert_booking):
        response = self.client.post(
            "/booking",
            data=self.booking_data(
                check_in=(date.today() - timedelta(days=1)).isoformat(),
                check_out=date.today().isoformat(),
            ),
        )

        self.assertIn(b"Check-in date cannot be in the past.", response.data)
        insert_booking.assert_not_called()

    @patch("app.routes.insert_booking")
    def test_invalid_booking_contact_and_room_are_rejected(self, insert_booking):
        response = self.client.post(
            "/booking",
            data=self.booking_data(
                email="not-an-email",
                phone="not-a-phone",
                room="unknown-room",
            ),
        )

        self.assertIn(b"Please enter a valid email address.", response.data)
        self.assertIn(b"Please enter a valid phone number.", response.data)
        self.assertIn(b"Please select a listed room category.", response.data)
        insert_booking.assert_not_called()

    @patch("app.routes.insert_booking")
    def test_empty_booking_fields_are_rejected(self, insert_booking):
        response = self.client.post("/booking", data=self.booking_data(name=""))

        self.assertIn(b"Please provide your name.", response.data)
        insert_booking.assert_not_called()

    @patch("app.routes.insert_booking", side_effect=psycopg2.OperationalError)
    def test_database_failure_does_not_show_booking_success(self, insert_booking):
        response = self.client.post("/booking", data=self.booking_data())

        self.assertIn(b"We couldn&#39;t save your enquiry right now.", response.data)
        self.assertNotIn(b"Your stay enquiry has been received.", response.data)

    @patch("app.routes.insert_contact_message")
    def test_contact_message_is_saved_and_acknowledged(self, insert_message):
        response = self.client.post(
            "/contact",
            data={"name": "A Guest", "email": "guest@example.com", "message": "Hello."},
        )

        self.assertEqual(response.status_code, 200)
        self.assertIn(b"Your message has been received", response.data)
        insert_message.assert_called_once_with("A Guest", "guest@example.com", "Hello.")

    @patch("app.routes.insert_contact_message")
    def test_empty_contact_fields_are_rejected(self, insert_message):
        response = self.client.post(
            "/contact",
            data={"name": "", "email": "guest@example.com", "message": ""},
        )

        self.assertIn(b"Please provide your name.", response.data)
        self.assertIn(b"Please provide a message.", response.data)
        insert_message.assert_not_called()

    @patch("app.routes.insert_contact_message", side_effect=psycopg2.OperationalError)
    def test_contact_database_failure_does_not_show_success(self, insert_message):
        response = self.client.post(
            "/contact",
            data={"name": "A Guest", "email": "guest@example.com", "message": "Hello."},
        )

        self.assertIn(b"We couldn&#39;t save your message right now.", response.data)
        self.assertNotIn(b"Your message has been received", response.data)


if __name__ == "__main__":
    unittest.main()
