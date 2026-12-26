
from flask import Flask, render_template, request, redirect,send_file
import sqlite3
import pandas as pd
import matplotlib.pyplot as plt
import io
import base64

app = Flask(__name__)


# Connect to database
def get_db_connection():
    conn = sqlite3.connect("database.db")
    conn.row_factory = sqlite3.Row
    return conn

def get_monthly_expenses():
    conn = get_db_connection()

    query = """
        SELECT date, amount
        FROM expenses
        WHERE date IS NOT NULL AND date != ''
    """

    df = pd.read_sql_query(query, conn)

    conn.close()

    if df.empty:
        return []

    df["date"] = pd.to_datetime(df["date"])

    df["month"] = df["date"].dt.strftime("%Y-%m")

    monthly_data = (
        df.groupby("month")["amount"]
        .sum()
        .reset_index()
    )

    return monthly_data.to_dict(orient="records")


def get_monthly_comparison():
    conn = get_db_connection()

    income_df = pd.read_sql_query(
        "SELECT date, amount FROM income",
        conn
    )

    expense_df = pd.read_sql_query(
        "SELECT date, amount FROM expenses",
        conn
    )

    conn.close()

    income_df = income_df.dropna(subset=["date"])
    expense_df = expense_df.dropna(subset=["date"])

    if not income_df.empty:
        income_df["date"] = pd.to_datetime(income_df["date"])
        income_df["month"] = income_df["date"].dt.strftime("%Y-%m")

        income_monthly = (
            income_df.groupby("month")["amount"]
            .sum()
            .reset_index()
        )

        income_monthly.rename(
            columns={"amount": "income"},
            inplace=True
        )
    else:
        income_monthly = pd.DataFrame(
            columns=["month", "income"]
        )

    if not expense_df.empty:
        expense_df["date"] = pd.to_datetime(expense_df["date"])
        expense_df["month"] = expense_df["date"].dt.strftime("%Y-%m")

        expense_monthly = (
            expense_df.groupby("month")["amount"]
            .sum()
            .reset_index()
        )

        expense_monthly.rename(
            columns={"amount": "expenses"},
            inplace=True
        )
    else:
        expense_monthly = pd.DataFrame(
            columns=["month", "expenses"]
        )

    comparison = pd.merge(
        income_monthly,
        expense_monthly,
        on="month",
        how="outer"
    ).fillna(0)

    comparison["savings"] = (
    comparison["income"] - comparison["expenses"]
)

    comparison["savings_percentage"] = (
    comparison["savings"]
    .div(comparison["income"].replace(0, float("nan")))
    .mul(100)
    .fillna(0)
    .round(2)

)
    return comparison.to_dict(orient="records")



def get_category_expenses():
    conn = get_db_connection()

    df = pd.read_sql_query(
        "SELECT category, amount FROM expenses",
        conn
    )

    conn.close()

    if df.empty:
        return []

    category_data = (
        df.groupby("category")["amount"]
        .sum()
        .reset_index()
    )

    category_data = category_data.sort_values(
        "amount",
        ascending=False
    )

    return category_data.to_dict(orient="records")

def generate_monthly_chart():
    monthly_data = get_monthly_expenses()

    if not monthly_data:
        return None

    df = pd.DataFrame(monthly_data)

    plt.figure(figsize=(9, 5))

    plt.bar(df["month"], df["amount"])

    plt.title("Monthly Expenses")
    plt.xlabel("Month")
    plt.ylabel("Amount (₹)")

    plt.xticks(rotation=45)
    plt.tight_layout()

    image_buffer = io.BytesIO()

    plt.savefig(image_buffer, format="png")
    image_buffer.seek(0)

    chart_image = base64.b64encode(
        image_buffer.getvalue()
    ).decode("utf-8")

    plt.close()

    return chart_image


def generate_comparison_chart():
    monthly_data = get_monthly_comparison()

    if not monthly_data:
        return None

    df = pd.DataFrame(monthly_data)

    plt.figure(figsize=(10, 5))

    x = range(len(df))
    width = 0.35

    plt.bar(
        [i - width / 2 for i in x],
        df["income"],
        width,
        label="Income"
    )

    plt.bar(
        [i + width / 2 for i in x],
        df["expenses"],
        width,
        label="Expenses"
    )

    plt.title("Monthly Income vs Expenses")
    plt.xlabel("Month")
    plt.ylabel("Amount (₹)")

    plt.xticks(x, df["month"], rotation=45)

    plt.legend()
    plt.tight_layout()

    image_buffer = io.BytesIO()

    plt.savefig(image_buffer, format="png")
    image_buffer.seek(0)

    chart_image = base64.b64encode(
        image_buffer.getvalue()
    ).decode("utf-8")

    plt.close()

    return chart_image



def generate_category_chart():
    data = get_category_expenses()

    if not data:
        return None

    categories = [item["category"] for item in data]
    amounts = [item["amount"] for item in data]

    plt.figure(figsize=(7, 7))
    plt.pie(amounts, labels=categories, autopct="%1.1f%%", startangle=90)
    plt.title("Category-wise Expense Distribution")

    img = io.BytesIO()
    plt.savefig(img, format="png", bbox_inches="tight")
    img.seek(0)

    chart = base64.b64encode(img.getvalue()).decode("utf-8")
    plt.close()

    return chart

# Create database tables
def create_table():
    conn = get_db_connection()

    # Expenses table
    conn.execute("""
        CREATE TABLE IF NOT EXISTS expenses (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            name TEXT NOT NULL,
            amount REAL NOT NULL,
            category TEXT NOT NULL
        )
    """)

    # Check existing expense columns
    expense_columns = [
        row["name"] for row in
        conn.execute("PRAGMA table_info(expenses)").fetchall()
    ]

    if "date" not in expense_columns:
        conn.execute(
            "ALTER TABLE expenses ADD COLUMN date TEXT"
        )

    # Check existing income columns
    income_columns = [
        row["name"] for row in
        conn.execute("PRAGMA table_info(income)").fetchall()
    ]

    if "date" not in income_columns:
        conn.execute(
            "ALTER TABLE income ADD COLUMN date TEXT"
        )


    # Income table
    conn.execute("""
        CREATE TABLE IF NOT EXISTS income (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            name TEXT NOT NULL,
            amount REAL NOT NULL,
            category TEXT NOT NULL
        )
    """)

    conn.commit()
    conn.close()

#home
@app.route("/")
def home():
    conn = get_db_connection()
    
    # Get all expenses
    expenses = conn.execute(
        "SELECT * FROM expenses ORDER BY id DESC"
    ).fetchall()

    # Get all income records
    income_records = conn.execute(
        "SELECT * FROM income ORDER BY id DESC"
    ).fetchall()

    # Calculate total expenses
    total_expenses = conn.execute(
        "SELECT SUM(amount) FROM expenses"
    ).fetchone()[0]

    # Calculate total income
    total_income = conn.execute(
        "SELECT SUM(amount) FROM income"
    ).fetchone()[0]

    conn.close()

    total_expenses = total_expenses or 0
    total_income = total_income or 0

    balance = total_income - total_expenses
    monthly_expenses = get_monthly_expenses()
    chart_image = generate_monthly_chart()
    monthly_comparison = get_monthly_comparison()
    comparison_chart = generate_comparison_chart()
    category_expenses = get_category_expenses()
    category_chart = generate_category_chart()
    return render_template(
        "index.html",
        expenses=expenses,
        income_records=income_records,
        total_expenses=total_expenses,
        total_income=total_income,
        balance=balance,
        monthly_expenses=monthly_expenses,
        chart_image=chart_image,
        monthly_comparison = monthly_comparison,
        comparison_chart = comparison_chart,
        category_expenses = category_expenses,
        category_chart = category_chart
     )


# Add expense
@app.route("/add", methods=["POST"])
def add_expense():
    name = request.form["name"]
    amount = request.form["amount"]
    category = request.form["category"]
    date = request.form["date"]

    conn = get_db_connection()

    conn.execute(
        """INSERT INTO expenses
           (name, amount, category, date)
           VALUES (?, ?, ?, ?)""",
        (name, amount, category, date)
    )

    conn.commit()
    conn.close()

    return redirect("/")




# Add income
@app.route("/add_income", methods=["POST"])
def add_income():
    name = request.form["name"]
    amount = request.form["amount"]
    category = request.form["category"]
    date = request.form["date"]

    conn = get_db_connection()

    conn.execute(
        """INSERT INTO income
           (name, amount, category, date)
           VALUES (?, ?, ?, ?)""",
        (name, amount, category, date)
    )

    conn.commit()
    conn.close()

    return redirect("/")


# Delete expense
@app.route("/delete/<int:id>", methods=["POST"])
def delete_expense(id):
    conn = get_db_connection()

    conn.execute(
        "DELETE FROM expenses WHERE id = ?",
        (id,)
    )

    conn.commit()
    conn.close()

    return redirect("/")


# Delete income
@app.route("/delete-income/<int:id>", methods=["POST"])
def delete_income(id):
    conn = get_db_connection()

    conn.execute(
        "DELETE FROM income WHERE id = ?",
        (id,)
    )

    conn.commit()
    conn.close()

    return redirect("/")


# Edit expense - display existing details
@app.route("/edit/<int:id>")
def edit_expense(id):
    conn = get_db_connection()

    expense = conn.execute(
        "SELECT * FROM expenses WHERE id = ?",
        (id,)
    ).fetchone()

    conn.close()

    if expense is None:
        return "Expense not found", 404

    return render_template("edit.html", expense=expense)


# Edit income - display existing details
@app.route("/edit-income/<int:id>")
def edit_income(id):
    conn = get_db_connection()

    income = conn.execute(
        "SELECT * FROM income WHERE id = ?",
        (id,)
    ).fetchone()

    conn.close()

    if income is None:
        return "Income not found", 404

    return render_template("edit_income.html", income=income)



# Update expense
@app.route("/update/<int:id>", methods=["POST"])
def update_expense(id):
    name = request.form["name"]
    amount = request.form["amount"]
    category = request.form["category"]
    date = request.form["date"]

    conn = get_db_connection()

    conn.execute(
        """UPDATE expenses
           SET name = ?, amount = ?, category = ?,date = ?
           WHERE id = ?""",
        (name, amount, category, date, id)
    )

    conn.commit()
    conn.close()

    return redirect("/")


# Update income
@app.route("/update-income/<int:id>", methods=["POST"])
def update_income(id):
    name = request.form["name"]
    amount = request.form["amount"]
    category = request.form["category"]
    date = request.form["date"]

    conn = get_db_connection()

    conn.execute(
        """UPDATE income
           SET name = ?, amount = ?, category = ?, date = ?
           WHERE id = ?""",
        (name, amount, category, date, id)
    )

    conn.commit()
    conn.close()

    return redirect("/")



# Export expenses to CSV
@app.route("/export-expenses")
def export_expenses():
    conn = get_db_connection()

    df = pd.read_sql_query(
        "SELECT * FROM expenses",
        conn
    )

    conn.close()

    output = io.BytesIO()

    output.write(df.to_csv(index=False).encode("utf-8"))
    output.seek(0)

    return send_file(
        output,
        mimetype="text/csv",
        as_attachment=True,
        download_name="expenses.csv"
    )

# Export income to CSV
@app.route("/export-income")
def export_income():
    conn = get_db_connection()

    df = pd.read_sql_query(
        "SELECT * FROM income",
        conn
    )

    conn.close()

    output = io.BytesIO()

    output.write(df.to_csv(index=False).encode("utf-8"))
    output.seek(0)

    return send_file(
        output,
        mimetype="text/csv",
        as_attachment=True,
        download_name="income.csv"
    )
 
# Export expenses to Excel
@app.route("/export-excel")
def export_excel():
    conn = get_db_connection()

    df = pd.read_sql_query(
        "SELECT * FROM expenses",
        conn
    )

    conn.close()

    output = io.BytesIO()

    with pd.ExcelWriter(output, engine="openpyxl") as writer:
        df.to_excel(
            writer,
            index=False,
            sheet_name="Expenses"
        )

    output.seek(0)

    return send_file(
        output,
        mimetype="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
        as_attachment=True,
        download_name="expenses.xlsx"
    )


# Export income to Excel
@app.route("/export-income-excel")
def export_income_excel():
    conn = get_db_connection()

    df = pd.read_sql_query(
        "SELECT * FROM income",
        conn
    )

    conn.close()

    output = io.BytesIO()

    with pd.ExcelWriter(output, engine="openpyxl") as writer:
        df.to_excel(
            writer,
            index=False,
            sheet_name="Income"
        )

    output.seek(0)

    return send_file(
        output,
        mimetype="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
        as_attachment=True,
        download_name="income.xlsx"
    )




if __name__ == "__main__":
    create_table()
    app.run(debug=True)
