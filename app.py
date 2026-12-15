import os
from flask import Flask, send_from_directory, jsonify, request
from flask_security import Security, SQLAlchemyUserDatastore, hash_password

from backend.models import User, Role, Parking_lot, Parking_spot
from backend.routes import auth_bp
from backend.config import LocalDevelopmentConfig
from backend.extensions import db, mail
import click

app = Flask(__name__, static_folder="frontend", static_url_path="/static")
app.config.from_object(LocalDevelopmentConfig)

db.init_app(app)
mail.init_app(app)
user_datastore = SQLAlchemyUserDatastore(db, User, Role)
security = Security(app, user_datastore)

app.register_blueprint(auth_bp)

@app.route('/')
def index():
    return app.send_static_file('index.html')

@app.errorhandler(404)
def not_found(e):
    if request.path.startswith('/api/'):
        return jsonify({'message': 'Not found'}), 404
    if request.path.endswith((".css", ".js")):
        return "Not found", 404
    return app.send_static_file('index.html')

@app.errorhandler(500)
def internal_error(e):
    if request.path.startswith('/api/'):
        return jsonify({'message': 'Internal server error'}), 500
    return app.send_static_file('index.html')

@app.route('/<path:path>')
def static_proxy(path):
    if path.startswith("api/"):
        return jsonify(message="Not found"), 404
    if path.endswith((".css", ".js")):
        return send_from_directory(app.static_folder, path)
    static_file = os.path.join(app.static_folder, path)
    if os.path.exists(static_file):
        return send_from_directory(app.static_folder, path)
    return app.send_static_file('index.html')

@app.cli.command("create-admin")
@click.argument("email")
@click.password_option()
def create_admin(email, password):
    """Create an administrator without storing a password in source."""
    email = email.strip().lower()
    if len(password) < 12 or "@" not in email:
        raise click.ClickException("Enter an email and at least 12 password characters.")
    create_initial_data()
    if user_datastore.find_user(email=email):
        raise click.ClickException("Email already registered.")
    user_datastore.create_user(email=email, password=hash_password(password),
                               roles=["admin"], full_name="Administrator")
    db.session.commit()
    click.echo("Administrator created.")


def create_initial_data():
    db.create_all()
    user_datastore.find_or_create_role(name="admin", description="Administrator")
    user_datastore.find_or_create_role(name="user", description="Customer")
    parking_lots = [
        ('India', 'Mumbai', 'Gateway Road', 400001, 'Gateway Prime', 5),
        ('India', 'Mumbai', 'Marine Drive', 400002, 'Marine Prime', 3),
        ('India', 'Delhi', 'Connaught Place', 110001, 'Connaught Prime', 4),
        ('India', 'Delhi', 'Karol Bagh', 110005, 'Karol Prime', 2),
        ('USA', 'New York', '5th Avenue', 10001, '5th Prime', 6),
        ('USA', 'New York', 'Wall Street', 10005, 'Wall Prime', 2),
        ('USA', 'San Francisco', 'Market Street', 94103, 'Market Prime', 3),
        ('USA', 'San Francisco', 'Mission Street', 94110, 'Mission Prime', 4),
    ]
    for country, city, address, pincode, prime_location_name, number_of_spots in parking_lots:
        lot = Parking_lot.query.filter_by(
            country=country, city=city, address=address, pincode=pincode
        ).first()
        if not lot:
            lot = Parking_lot(
                country=country,
                city=city,
                address=address,
                pincode=pincode,
                prime_location_name=prime_location_name,
                price=50,
                number_of_spots=number_of_spots
            )
            db.session.add(lot)
            db.session.flush()
            for i in range(number_of_spots):
                spot = Parking_spot(
                    lot_id=lot.id
                )
                db.session.add(spot)
    db.session.commit()




if __name__ == '__main__':
    with app.app_context():
        create_initial_data()
    app.run()