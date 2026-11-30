import os
from datetime import date, timedelta

import pyodbc
from flask import Flask, redirect, render_template_string, request, url_for

app = Flask(__name__)

PAGE = """
<!doctype html>
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>Smart Grocery Inventory</title>
<style>
 body{font-family:Arial;max-width:800px;margin:20px auto;padding:0 12px}
 table{border-collapse:collapse;width:100%} td,th{border:1px solid #999;padding:6px}
 input,button{padding:6px;margin:3px} .low{background:#ffe0e0} .msg{color:green}
</style>
<h1>Smart Grocery Inventory</h1>
<p>Products: {{ rows|length }} | Need attention: {{ alerts }}</p>
{% if request.args.get('saved') %}<p class="msg">Saved successfully.</p>{% endif %}
<h2>Add product</h2>
<form method="post" action="/add">
 <input name="name" placeholder="Name" required maxlength="100">
 <input name="category" placeholder="Category" maxlength="50">
 <input name="quantity" type="number" min="0" placeholder="Quantity" required>
 <input name="price" type="number" min="0" step="0.01" placeholder="Price" required>
 <input name="reorder" type="number" min="0" value="5" title="Reorder level" required>
 <label>Expiry <input name="expiry" type="date"></label>
 <button>Add</button>
</form>
<h2>Stock (red = low or expiring in 7 days)</h2>
<table>
 <tr><th>Name</th><th>Category</th><th>Price</th><th>Expiry</th><th>Quantity</th></tr>
 {% for r in rows %}
 <tr class="{{ 'low' if r.Quantity <= r.ReorderLevel or (r.ExpiryDate and r.ExpiryDate <= soon) }}">
  <td>{{ r.Name }}</td><td>{{ r.Category }}</td><td>{{ r.Price }}</td><td>{{ r.ExpiryDate or '-' }}</td>
  <td><form method="post" action="/update/{{ r.ProductID }}">
   <input name="quantity" type="number" min="0" value="{{ r.Quantity }}" required><button>Update</button>
  </form></td>
 </tr>
 {% endfor %}
</table>
"""


def run(sql, *values, fetch=False):
    conn = pyodbc.connect(os.environ["SQL_CONNECTION"], timeout=60)
    try:
        cur = conn.cursor()
        cur.execute(sql, *values)
        rows = cur.fetchall() if fetch else None
        conn.commit()
        return rows
    finally:
        conn.close()


@app.route("/")
def home():
    rows = run("SELECT * FROM Products ORDER BY Name", fetch=True)
    soon = date.today() + timedelta(days=7)
    alerts = sum(1 for r in rows if r.Quantity <= r.ReorderLevel
                 or (r.ExpiryDate and r.ExpiryDate <= soon))
    return render_template_string(PAGE, rows=rows, soon=soon, alerts=alerts)


@app.route("/add", methods=["POST"])
def add():
    f = request.form
    run("INSERT INTO Products (Name, Category, Quantity, Price, ReorderLevel, ExpiryDate) "
        "VALUES (?, ?, ?, ?, ?, ?)",
        f["name"], f["category"], int(f["quantity"]), float(f["price"]),
        int(f["reorder"]), f["expiry"] or None)
    return redirect(url_for("home", saved=1))


@app.route("/update/<int:product_id>", methods=["POST"])
def update(product_id):
    run("UPDATE Products SET Quantity = ? WHERE ProductID = ?",
        int(request.form["quantity"]), product_id)
    return redirect(url_for("home", saved=1))
