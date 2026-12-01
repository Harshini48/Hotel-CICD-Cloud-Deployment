import re
from datetime import date

import psycopg2
from flask import Blueprint, current_app, render_template, request

from app.db import insert_booking, insert_contact_message

pages = Blueprint("pages", __name__)
EMAIL_PATTERN = re.compile(r"[^@\s]+@[^@\s]+\.[^@\s]+")
PHONE_PATTERN = re.compile(r"\+?[\d\s().-]+")

ROOMS = [
    {
        "slug": "deluxe-room",
        "name": "Deluxe Room",
        "description": "A calm, considered retreat with handcrafted details and the comforts of a private residence.",
        "price": "₹8,500",
        "capacity": "2 guests",
        "size": "340 sq. ft.",
        "image": "deluxe-room.jpg",
        "alt": "Quiet, light-filled deluxe guest room with a king bed",
        "features": ["King bed", "Rain shower", "Courtyard view"],
    },
    {
        "slug": "heritage-suite",
        "name": "Heritage Suite",
        "description": "An intimate suite where heritage-inspired textures meet generous living space.",
        "price": "₹14,500",
        "capacity": "3 guests",
        "size": "520 sq. ft.",
        "image": "heritage-suite.jpg",
        "alt": "Elegant heritage suite with warm natural materials and a seating area",
        "features": ["Separate lounge", "Soaking tub", "Butler service"],
    },
    {
        "slug": "garden-view",
        "name": "Premium Garden View Room",
        "description": "Wake to leafy garden views and the soft rhythm of a slower morning.",
        "price": "₹11,000",
        "capacity": "2 guests",
        "size": "390 sq. ft.",
        "image": "garden-view.jpg",
        "alt": "Garden-facing resort accommodation framed by lush greenery",
        "features": ["Private balcony", "King bed", "Garden access"],
    },
    {
        "slug": "royal-suite",
        "name": "Royal Luxury Suite",
        "description": "Our most spacious sanctuary, created for unhurried celebrations and special stays.",
        "price": "₹22,000",
        "capacity": "4 guests",
        "size": "860 sq. ft.",
        "image": "royal-suite.jpg",
        "alt": "Spacious luxury suite with refined furnishings and a restful king bed",
        "features": ["Private terrace", "Living room", "Personal host"],
    },
]


@pages.get("/")
def home():
    return render_template("index.html", rooms=ROOMS[:3])


@pages.get("/rooms")
def rooms():
    return render_template("rooms.html", rooms=ROOMS)


@pages.get("/about")
def about():
    return render_template("about.html")


@pages.get("/experiences")
def experiences():
    return render_template("experiences.html")


@pages.route("/contact", methods=["GET", "POST"])
def contact():
    errors = []
    submitted = False
    values = request.form if request.method == "POST" else {}

    if request.method == "POST":
        name = request.form.get("name", "").strip()
        email = request.form.get("email", "").strip()
        contact_message = request.form.get("message", "").strip()

        if not name:
            errors.append("Please provide your name.")
        elif len(name) > 100:
            errors.append("Your name must be 100 characters or fewer.")
        if not email:
            errors.append("Please provide your email address.")
        elif len(email) > 255 or not EMAIL_PATTERN.fullmatch(email):
            errors.append("Please enter a valid email address.")
        if not contact_message:
            errors.append("Please provide a message.")

        if not errors:
            try:
                insert_contact_message(name, email, contact_message)
            except psycopg2.Error:
                current_app.logger.error("Could not save contact message to the database.")
                errors.append("We couldn't save your message right now. Please try again later.")
            else:
                submitted = True

    return render_template(
        "contact.html",
        errors=errors,
        submitted=submitted,
        values=values,
    )


@pages.route("/booking", methods=["GET", "POST"])
def booking():
    values = request.form if request.method == "POST" else request.args
    errors = []
    submitted = False

    if request.method == "POST":
        required_fields = ("name", "email", "phone", "check_in", "check_out", "guests", "room")
        errors.extend(
            f"Please provide your {field.replace('_', ' ')}."
            for field in required_fields
            if not request.form.get(field, "").strip()
        )

        email = request.form.get("email", "").strip()
        if email and not EMAIL_PATTERN.fullmatch(email):
            errors.append("Please enter a valid email address.")
        if len(email) > 255:
            errors.append("Email address must be 255 characters or fewer.")

        guest_name = request.form.get("name", "").strip()
        if len(guest_name) > 100:
            errors.append("Your name must be 100 characters or fewer.")

        phone = request.form.get("phone", "").strip()
        if phone and (
            len(phone) > 20
            or not PHONE_PATTERN.fullmatch(phone)
            or not 7 <= sum(character.isdigit() for character in phone) <= 15
        ):
            errors.append("Please enter a valid phone number.")

        guest_count = request.form.get("guests", "")
        if guest_count and guest_count not in {"1", "2", "3", "4"}:
            errors.append("Please select between 1 and 4 guests.")

        room_slug = request.form.get("room", "")
        if room_slug and room_slug not in {room["slug"] for room in ROOMS}:
            errors.append("Please select a listed room category.")

        parsed_check_in = None
        parsed_check_out = None
        if not errors:
            try:
                check_in_value = request.form["check_in"]
                check_out_value = request.form["check_out"]
                parsed_check_in = date.fromisoformat(check_in_value)
                parsed_check_out = date.fromisoformat(check_out_value)
                if (
                    parsed_check_in.isoformat() != check_in_value
                    or parsed_check_out.isoformat() != check_out_value
                ):
                    raise ValueError
            except ValueError:
                errors.append("Please enter valid check-in and check-out dates.")
            else:
                if parsed_check_in < date.today():
                    errors.append("Check-in date cannot be in the past.")
                if parsed_check_out <= parsed_check_in:
                    errors.append("Check-out must be after check-in.")

        if not errors:
            room = next(room for room in ROOMS if room["slug"] == room_slug)
            try:
                insert_booking(
                    guest_name=guest_name,
                    email=email,
                    phone=phone,
                    check_in=parsed_check_in,
                    check_out=parsed_check_out,
                    guests=int(guest_count),
                    room_type=room["name"],
                    special_requests=request.form.get("requests", "").strip(),
                )
            except psycopg2.Error:
                current_app.logger.error("Could not save booking enquiry to the database.")
                errors.append("We couldn't save your enquiry right now. Please try again later.")
            else:
                submitted = True

    selected_room = values.get("room", "")
    return render_template(
        "booking.html",
        rooms=ROOMS,
        values=values,
        selected_room=selected_room,
        errors=errors,
        submitted=submitted,
    )
