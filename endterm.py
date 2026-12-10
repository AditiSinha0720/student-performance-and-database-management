import streamlit as st
import pandas as pd
import numpy as np
import matplotlib.pyplot as plt
import sqlite3
from pathlib import Path

st.set_page_config(page_title="Student Performance Analytics", layout="wide")
st.title("Student Performance Analytics and Management System")

# Load and clean CSV
raw = pd.read_csv(raw = pd.read_csv(Path(__file__).parent / "StudentPerformanceFactors.csv"))
df = raw.copy()
for col in df.columns:
    if df[col].isna().any():
        df[col] = df[col].fillna(df[col].mode()[0])

df["Study_Efficiency"] = df["Exam_Score"] / df["Hours_Studied"].replace(0, np.nan)
df["Performance_Category"] = np.select(
    [df["Exam_Score"] >= 80, df["Exam_Score"] >= 60],
    ["Excellent", "Good"], default="Needs Improvement")

page = st.sidebar.radio("Select Module", ["Data Analysis", "Visualization", "Database Management"])

# MODULE 1
if page == "Data Analysis":
    st.header("NumPy and Pandas")
    st.subheader("First 10 records")
    st.dataframe(raw.head(10))
    st.subheader("Dataset Information")
    st.write("Rows:", raw.shape[0], "Columns:", raw.shape[1])
    st.dataframe(pd.DataFrame({"Data Type": raw.dtypes.astype(str),
                               "Non-null": raw.count(), "Missing": raw.isna().sum()}))
    st.write("Missing values after cleaning:", df.isna().sum().sum())
    st.subheader("NumPy Statistics")
    scores = df["Exam_Score"].to_numpy()
    hours = df["Hours_Studied"].to_numpy()
    st.write("Mean:", np.mean(scores))
    st.write("Median:", np.median(scores))
    st.write("Standard Deviation:", np.std(scores))
    st.write("Minimum Study Hours:", np.min(hours))
    st.write("Maximum Study Hours:", np.max(hours))
    st.write("Students scoring above 80:", np.sum(scores > 80))
    st.subheader("Dataset with New Columns")
    st.dataframe(df)

# MODULE 2
elif page == "Visualization":
    st.header("Data Exploration and Visualization")
    a, b, c = st.columns(3)
    a.metric("Average Exam Score", round(df.Exam_Score.mean(), 2))
    b.metric("Average Attendance", round(df.Attendance.mean(), 2))
    c.metric("Average Study Hours", round(df.Hours_Studied.mean(), 2))
    filtered = df.copy()
    for col in ["Gender", "Parental_Involvement", "Access_to_Resources", "Motivation_Level"]:
        options = df[col].unique().tolist()
        selected = st.sidebar.multiselect(col, options, default=options)
        filtered = filtered[filtered[col].isin(selected)]
    if filtered.empty:
        st.warning("No records match the filters.")
    else:
        fig, ax = plt.subplots(2, 2, figsize=(10, 7))
        filtered.groupby("Gender").Exam_Score.mean().plot.bar(ax=ax[0, 0])
        ax[0, 0].set_title("Average Score by Gender")
        filtered.Performance_Category.value_counts().plot.pie(ax=ax[0, 1], autopct="%1.1f%%")
        ax[0, 1].set_title("Performance Categories")
        ax[0, 1].set_ylabel("")
        ax[1, 0].hist(filtered.Exam_Score, bins=15, edgecolor="black")
        ax[1, 0].set_title("Exam Score Distribution")
        ax[1, 0].set_xlabel("Exam Score")
        ax[1, 1].scatter(filtered.Hours_Studied, filtered.Exam_Score, alpha=0.4)
        ax[1, 1].set_title("Study Hours vs Exam Score")
        ax[1, 1].set_xlabel("Hours Studied")
        ax[1, 1].set_ylabel("Exam Score")
        fig.tight_layout()
        st.pyplot(fig)
        plt.close(fig)
        st.subheader("Parental Involvement vs Average Score")
        st.dataframe(filtered.groupby("Parental_Involvement").Exam_Score.mean().round(2))
        st.dataframe(filtered)
        st.download_button("Download Filtered Records", filtered.to_csv(index=False), "filtered_students.csv", "text/csv")

# MODULE 3
else:
    st.header("SQLite Database Management")
    conn = sqlite3.connect(Path(__file__).parent / "student_performance.db")
    # Import CSV only once, retaining all original fields
    fields = ", ".join(f'"{c}" {"INTEGER" if pd.api.types.is_integer_dtype(raw[c]) else "TEXT"}' for c in raw.columns)
    conn.execute(f"CREATE TABLE IF NOT EXISTS student (Student_ID INTEGER PRIMARY KEY AUTOINCREMENT, Age INTEGER, {fields})")
    conn.execute("CREATE TABLE IF NOT EXISTS initialized (done INTEGER)")
    if not conn.execute("SELECT done FROM initialized").fetchone():
        cols = ", ".join(raw.columns)
        marks = ", ".join(["?"] * len(raw.columns))
        conn.executemany(f"INSERT INTO student ({cols}) VALUES ({marks})", df[raw.columns].itertuples(index=False, name=None))
        conn.execute("INSERT INTO initialized VALUES (1)")
        conn.commit()

    action = st.selectbox("Operation", ["Create", "Read", "Update", "Delete", "Search"])
    record = None
    if action in ["Update", "Delete", "Search"]:
        sid = st.number_input("Student ID", min_value=1, step=1)
        record = pd.read_sql_query("SELECT * FROM student WHERE Student_ID=?", conn, params=(sid,))
        if record.empty:
            st.warning("Student not found")
        else:
            st.dataframe(record)

    if action == "Create" or (action == "Update" and not record.empty):
        old = {} if action == "Create" else record.iloc[0].to_dict()
        with st.form("student_form"):
            genders = raw.Gender.unique().tolist()
            gender = st.selectbox("Gender", genders, index=genders.index(old.get("Gender", genders[0])))
            age = st.number_input("Age (0 if unknown)", min_value=0, step=1, value=int(old["Age"]) if pd.notna(old.get("Age")) else 0)
            hours = st.number_input("Hours Studied", min_value=0, step=1, value=int(old.get("Hours_Studied", 0)))
            attendance = st.number_input("Attendance", 0, 100, int(old.get("Attendance", 0)))
            score = st.number_input("Exam Score", min_value=0, step=1, value=int(old.get("Exam_Score", 0)))
            if st.form_submit_button("Save"):
                values = (gender, age or None, hours, attendance, score)
                if action == "Create":
                    conn.execute("INSERT INTO student (Gender, Age, Hours_Studied, Attendance, Exam_Score) VALUES (?, ?, ?, ?, ?)", values)
                else:
                    conn.execute("UPDATE student SET Gender=?, Age=?, Hours_Studied=?, Attendance=?, Exam_Score=? WHERE Student_ID=?", values + (sid,))
                conn.commit()
                st.success("Record saved successfully")
    if action == "Delete" and not record.empty:
        if st.button("Delete Student"):
            conn.execute("DELETE FROM student WHERE Student_ID=?", (sid,))
            conn.commit()
            st.success("Record deleted successfully")
    st.subheader("All Student Records")
    st.dataframe(pd.read_sql_query("SELECT * FROM student", conn))
    conn.close()