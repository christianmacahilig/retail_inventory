from flask import Flask, render_template, request, redirect, url_for
import mysql.connector, os, qrcode
from werkzeug.utils import secure_filename

app = Flask(__name__)
app.config['UPLOAD_FOLDER'] = 'static/images'
app.config['QR_FOLDER'] = 'static/qrcodes'
app.config['ALLOWED_EXTENSIONS'] = {'png', 'jpg', 'jpeg', 'gif'}

# Make sure folders exist
os.makedirs(app.config['UPLOAD_FOLDER'], exist_ok=True)
os.makedirs(app.config['QR_FOLDER'], exist_ok=True)

# ------------------- Database Connection -------------------
def get_db_connection():
    return mysql.connector.connect(
        host="localhost",
        user="root",
        password="",
        database="retail_store",
        port=3307
    )

# ------------------- Helpers -------------------
def allowed_file(filename):
    return '.' in filename and filename.rsplit('.', 1)[1].lower() in app.config['ALLOWED_EXTENSIONS']

def generate_qr(item_id, item_name):
    """Generate QR code for the item and save as PNG file."""
    qr_data = f"Item ID: {item_id}\nName: {item_name}"
    qr_img = qrcode.make(qr_data)
    qr_filename = f"{item_id}_{secure_filename(item_name)}.png"
    qr_path = os.path.join(app.config['QR_FOLDER'], qr_filename)
    qr_img.save(qr_path)
    return qr_filename

# ------------------- Routes -------------------

@app.route('/')
def index():
    db = get_db_connection()
    cursor = db.cursor(dictionary=True)
    cursor.execute("SELECT * FROM inventory")
    items = cursor.fetchall()
    cursor.close()
    db.close()
    return render_template('index.html', items=items)

@app.route('/add', methods=['GET', 'POST'])
def add_item():
    if request.method == 'POST':
        category = request.form['category']
        item_name = request.form['item_name']
        quantity = request.form['quantity']
        price = request.form['price']

        # Handle image upload
        image_file = request.files['image']
        filename = None
        if image_file and allowed_file(image_file.filename):
            filename = secure_filename(image_file.filename)
            image_path = os.path.join(app.config['UPLOAD_FOLDER'], filename)
            image_file.save(image_path)

        # Insert item first
        db = get_db_connection()
        cursor = db.cursor()
        cursor.execute(
            "INSERT INTO inventory (category, item_name, image, quantity, price) VALUES (%s, %s, %s, %s, %s)",
            (category, item_name, filename, quantity, price)
        )
        db.commit()
        item_id = cursor.lastrowid  # get the newly inserted item’s ID

        # Generate QR and update record
        qr_filename = generate_qr(item_id, item_name)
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
        quantity = request.form['quantity']
        price = request.form['price']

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

# ------------------- Run -------------------
if __name__ == '__main__':
    app.run(host='0.0.0.0', port=5000, debug=True)
