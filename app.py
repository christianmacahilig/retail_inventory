from flask import Flask, render_template, request, redirect, url_for
import mysql.connector, os, qrcode
from qrcode.image.pil import PilImage
from PIL import Image
from werkzeug.utils import secure_filename

app = Flask(__name__)
app.config['UPLOAD_FOLDER'] = 'static/images'
app.config['QR_FOLDER'] = 'static/qrcodes'
app.config['LOGO_PATH'] = 'static/images/Retail_Logo.png'
app.config['ALLOWED_EXTENSIONS'] = {'png', 'jpg', 'jpeg', 'gif'}

# Ensure folders exist
os.makedirs(app.config['UPLOAD_FOLDER'], exist_ok=True)
os.makedirs(app.config['QR_FOLDER'], exist_ok=True)

# Database connection
def get_db_connection():
    return mysql.connector.connect(
        host="localhost",
        user="root",
        password="",
        database="retail_store",
        port=3307
    )

# Allowed file types
def allowed_file(filename):
    return '.' in filename and filename.rsplit('.', 1)[1].lower() in app.config['ALLOWED_EXTENSIONS']

# Generate QR with store logo + details
def generate_qr(item_id, item_name, category, quantity, price):
    qr_data = (
        f"Jeany's Sari-Sari Store\n"
        f"----------------------------\n"
        f"Item ID: {item_id}\n"
        f"Name: {item_name}\n"
        f"Category: {category}\n"
        f"Quantity: {quantity}\n"
        f"Price: ₱{price:.2f}\n"
        f"Total Value: ₱{quantity * price:.2f}"
    )

    qr = qrcode.QRCode(
        version=1,
        error_correction=qrcode.constants.ERROR_CORRECT_H,
        box_size=10,
        border=4,
    )
    qr.add_data(qr_data)
    qr.make(fit=True)
    qr_img = qr.make_image(fill_color="black", back_color="white").convert('RGB')

    # Add logo
    try:
        logo = Image.open(app.config['LOGO_PATH'])
        qr_width, qr_height = qr_img.size
        logo_size = int(qr_width / 4)
        logo = logo.resize((logo_size, logo_size))
        pos = ((qr_width - logo_size) // 2, (qr_height - logo_size) // 2)
        qr_img.paste(logo, pos, mask=logo if logo.mode == 'RGBA' else None)
    except Exception as e:
        print(f"⚠️ Logo not added: {e}")

    qr_filename = f"{item_id}_{secure_filename(item_name)}.png"
    qr_path = os.path.join(app.config['QR_FOLDER'], qr_filename)
    qr_img.save(qr_path)
    return qr_filename

# --------------------------------------------------------------------
# ROUTES
# --------------------------------------------------------------------

@app.route('/')
def index():
    db = get_db_connection()
    cursor = db.cursor(dictionary=True)
    cursor.execute("SELECT * FROM inventory")
    items = cursor.fetchall()
    cursor.close()
    db.close()
    return render_template('index.html', items=items)

@app.route('/dashboard')
def dashboard():
    db = get_db_connection()
    cursor = db.cursor(dictionary=True)

    # Total items
    cursor.execute("SELECT COUNT(*) AS total_items FROM inventory")
    total_items = cursor.fetchone()['total_items']

    # Total inventory value
    cursor.execute("SELECT SUM(quantity * price) AS total_value FROM inventory")
    total_value = cursor.fetchone()['total_value'] or 0

    # Total categories
    cursor.execute("SELECT COUNT(DISTINCT category) AS total_categories FROM inventory")
    total_categories = cursor.fetchone()['total_categories']

    # Low stock alert (quantity <= 5)
    cursor.execute("SELECT * FROM inventory WHERE quantity <= 5")
    low_stock = cursor.fetchall()

    cursor.close()
    db.close()

    return render_template(
        'dashboard.html',
        total_items=total_items,
        total_value=total_value,
        total_categories=total_categories,
        low_stock=low_stock
    )

@app.route('/add', methods=['GET', 'POST'])
def add_item():
    if request.method == 'POST':
        category = request.form['category']
        item_name = request.form['item_name']
        quantity = int(request.form['quantity'])
        price = float(request.form['price'])

        image_file = request.files['image']
        filename = None
        if image_file and allowed_file(image_file.filename):
            filename = secure_filename(image_file.filename)
            image_path = os.path.join(app.config['UPLOAD_FOLDER'], filename)
            image_file.save(image_path)

        db = get_db_connection()
        cursor = db.cursor()
        cursor.execute(
            "INSERT INTO inventory (category, item_name, image, quantity, price) VALUES (%s, %s, %s, %s, %s)",
            (category, item_name, filename, quantity, price)
        )
        db.commit()
        item_id = cursor.lastrowid

        qr_filename = generate_qr(item_id, item_name, category, quantity, price)
        cursor.execute("UPDATE inventory SET qr_code = %s WHERE id = %s", (qr_filename, item_id))
        db.commit()

        cursor.close()
        db.close()
        return redirect(url_for('index'))

    return render_template('add_item.html')

@app.route('/edit/<int:id>', methods=['GET', 'POST'])
def edit_item(id):
    db = get_db_connection()
    cursor = db.cursor(dictionary=True)
    if request.method == 'POST':
        category = request.form['category']
        item_name = request.form['item_name']
        quantity = int(request.form['quantity'])
        price = float(request.form['price'])

        image_file = request.files['image']
        filename = None
        if image_file and allowed_file(image_file.filename):
            filename = secure_filename(image_file.filename)
            image_path = os.path.join(app.config['UPLOAD_FOLDER'], filename)
            image_file.save(image_path)
            cursor.execute("""
                UPDATE inventory
                SET category=%s, item_name=%s, image=%s, quantity=%s, price=%s
                WHERE id=%s
            """, (category, item_name, filename, quantity, price, id))
        else:
            cursor.execute("""
                UPDATE inventory
                SET category=%s, item_name=%s, quantity=%s, price=%s
                WHERE id=%s
            """, (category, item_name, quantity, price, id))

        db.commit()

        qr_filename = generate_qr(id, item_name, category, quantity, price)
        cursor.execute("UPDATE inventory SET qr_code = %s WHERE id = %s", (qr_filename, id))
        db.commit()

        cursor.close()
        db.close()
        return redirect(url_for('index'))

    cursor.execute("SELECT * FROM inventory WHERE id = %s", (id,))
    item = cursor.fetchone()
    cursor.close()
    db.close()
    return render_template('edit_item.html', item=item)

@app.route('/delete/<int:id>')
def delete_item(id):
    db = get_db_connection()
    cursor = db.cursor()
    cursor.execute("DELETE FROM inventory WHERE id = %s", (id,))
    db.commit()
    cursor.close()
    db.close()
    return redirect(url_for('index'))

# --------------------------------------------------------------------

if __name__ == '__main__':
    app.run(host='0.0.0.0', port=5000, debug=True)
