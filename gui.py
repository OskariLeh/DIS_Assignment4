# Tkinter front end: shows transactions from PostgreSQL, MongoDB or both (merged),
# chosen from a drop-down list.

import tkinter as tk
from tkinter import ttk, messagebox
from app import (fetch_pg, fetch_mongo, fetch_all, FIELDS, initialize_dbs,
                 create_transaction, update_transaction, delete_transaction)

# Drop-down label -> function that fetches the rows for that choice
SOURCES = {"PostgreSQL": fetch_pg, "MongoDB": fetch_mongo, "Both (merged)": fetch_all}


def open_editor(root, row, on_change):
    #Open a popup with a transaction's fields in editable entries.
    popup = tk.Toplevel(root)
    popup.title("New transaction" if row is None else f"Transaction {row['Transaction_ID']}")
    popup.transient(root)

    form = ttk.Frame(popup, padding=8)
    form.pack(fill="both", expand=True)
    entries = {}
    half = (len(FIELDS) + 1) // 2
    for i, field in enumerate(FIELDS):
        grid_row, grid_col = i % half, (i // half) * 2
        ttk.Label(form, text=field).grid(row=grid_row, column=grid_col, sticky="w", padx=(0, 4), pady=1)
        entry = ttk.Entry(form, width=30)
        if row is not None and row[field] is not None:
            entry.insert(0, str(row[field]))
        entry.grid(row=grid_row, column=grid_col + 1, sticky="w", padx=(0, 12), pady=1)
        entries[field] = entry
    if row is None:
        entries["Transaction_ID"].insert(0, "(generated on create)")
    entries["Transaction_ID"].config(state="readonly")

    def create_clicked():
        #Check every field (except the auto-generated Transaction_ID) is filled, then insert
        #via app.create_transaction. Shows errors instead of closing. Returns: None.
        data = {field: entry.get().strip() for field, entry in entries.items() if field != "Transaction_ID"}
        empty = [field for field, value in data.items() if value == ""]
        if empty:
            messagebox.showerror("Missing fields", "Fill in all fields:\n" + ", ".join(empty), parent=popup)
            return
        try:
            new_id = create_transaction(data)
        except Exception as error:
            messagebox.showerror("Create failed", str(error), parent=popup)
            return
        messagebox.showinfo("Created", f"Created transaction {new_id}", parent=popup)
        popup.destroy()
        on_change()

    def update_clicked():
        #Send the edited values to app.update_transaction; show errors instead of closing.
        data = {field: entry.get() for field, entry in entries.items()}
        try:
            update_transaction(data)
        except Exception as error:
            messagebox.showerror("Update failed", str(error), parent=popup)
            return
        popup.destroy()
        on_change()

    def delete_clicked():
        #Confirm, then delete the transaction via app.delete_transaction. Returns: None.
        if not messagebox.askyesno("Delete", f"Delete {row['Transaction_ID']}?", parent=popup):
            return
        try:
            delete_transaction(row["Transaction_ID"])
        except Exception as error:
            messagebox.showerror("Delete failed", str(error), parent=popup)
            return
        popup.destroy()
        on_change()

    buttons = ttk.Frame(popup, padding=(8, 0, 8, 8))
    buttons.pack(fill="x")
    if row is None:
        ttk.Button(buttons, text="Create", command=create_clicked).pack(side="right", padx=4)
    else:
        ttk.Button(buttons, text="Update", command=update_clicked).pack(side="right", padx=4)
        ttk.Button(buttons, text="Delete", command=delete_clicked).pack(side="right")
    return


def build_window():
    #Build the main window: a source drop-down, a row-count label and a scrollable table.
    #Returns: the Tk root window (call .mainloop() on it to run).
    root = tk.Tk()
    root.title("Sales transactions")
    root.geometry("1200x600")

    top = ttk.Frame(root)
    top.pack(fill="x", padx=8, pady=8)
    ttk.Label(top, text="Database:").pack(side="left")
    source = ttk.Combobox(top, values=list(SOURCES), state="readonly", width=20)
    source.pack(side="left", padx=4)
    count_label = ttk.Label(top)
    count_label.pack(side="left", padx=12)

    table_frame = ttk.Frame(root)
    table_frame.pack(fill="both", expand=True, padx=8, pady=(0, 8))
    tree = ttk.Treeview(table_frame, columns=FIELDS, show="headings")
    for field in FIELDS:
        tree.heading(field, text=field)
        tree.column(field, width=120, stretch=False)
    yscroll = ttk.Scrollbar(table_frame, orient="vertical", command=tree.yview)
    xscroll = ttk.Scrollbar(table_frame, orient="horizontal", command=tree.xview)
    tree.configure(yscrollcommand=yscroll.set, xscrollcommand=xscroll.set)
    tree.grid(row=0, column=0, sticky="nsew")
    yscroll.grid(row=0, column=1, sticky="ns")
    xscroll.grid(row=1, column=0, sticky="ew")
    table_frame.rowconfigure(0, weight=1)
    table_frame.columnconfigure(0, weight=1)

    # Transaction_ID -> row dict for the rows currently shown (tree item ids are the IDs)
    rows_by_id = {}

    def show_selected(event=None):
        #Reload the table with rows from the source chosen in the drop-down.
        rows = SOURCES[source.get()]()
        tree.delete(*tree.get_children())
        rows_by_id.clear()
        for row in rows:
            rows_by_id[row["Transaction_ID"]] = row
            tree.insert("", "end", iid=row["Transaction_ID"],
                        values=["" if row[f] is None else row[f] for f in FIELDS])
        count_label.config(text=f"{len(rows)} rows")

    def row_clicked(event):
        #Open the editor popup for the clicked row (ignores clicks on headers/empty space).
        item = tree.identify_row(event.y)
        if item and tree.identify_region(event.x, event.y) == "cell":
            open_editor(root, rows_by_id[item], show_selected)

    def reset_clicked():
        #Confirm, then wipe both databases, reload the CSV and refresh the table. Returns: None.
        if not messagebox.askyesno("Reset", "Wipe both databases and reload the CSV?"):
            return
        initialize_dbs()
        show_selected()

    ttk.Button(top, text="Reset databases", command=reset_clicked).pack(side="right")
    ttk.Button(top, text="New row", command=lambda: open_editor(root, None, show_selected)).pack(side="right", padx=4)
    source.bind("<<ComboboxSelected>>", show_selected)
    tree.bind("<ButtonRelease-1>", row_clicked)
    source.current(0)
    show_selected()
    return root


if __name__ == "__main__":
    build_window().mainloop()
