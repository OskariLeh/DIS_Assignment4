"""Create a program that uses a NoSQL and an SQL database.
Add the attached CSV file as data to your databases so that
1/3 exists in the NoSQL database, 
1/3 exists in the SQL database and 
1/3 exists in both. 
Implement a front where 
a user can search for all data that exists in the databases and individually each database. 
Allow the user to modify the data and implement a replication protocol in your system."""

import pymongo
import psycopg
import csv
from models import Transaction


#Database connections
postgres_db = psycopg.connect(host="localhost", port="5432", dbname="assignment_4", user="postgres", password="admin")
pg_cursor = postgres_db.cursor()

#mongodb
mongo_connection = pymongo.MongoClient("mongodb://localhost:27017")
mongo_db = mongo_connection["assignment_4"]
mongo_collection = mongo_db["transactions"]

# JSON schema type -> Postgres column type
PG_TYPES = {"string": "TEXT", "integer": "INTEGER", "number": "DOUBLE PRECISION"}


def pg_columns():
    #Derive Postgres columns from the Transaction model's JSON schema, i.e. the same
    #types model_dump(mode="json") produces for Mongo.
    columns = []
    for name, prop in Transaction.model_json_schema()["properties"].items():
        # Optional fields appear as anyOf [{type: X}, {type: null}]
        json_type = prop.get("type") or next(t["type"] for t in prop["anyOf"] if t["type"] != "null")
        columns.append((name, PG_TYPES[json_type]))
    return columns


def create_pg_schema():
    #create the Postgres transactions table from the Transactions pydantic model.
    #Drops any existing table. Returns: list of column names in insert order.
    columns = pg_columns()
    column_defs = ", ".join(f"{name} {pg_type}" for name, pg_type in columns)
    pg_cursor.execute("DROP TABLE IF EXISTS transactions;")
    pg_cursor.execute(f"CREATE TABLE transactions ({column_defs}, PRIMARY KEY (Transaction_ID));")
    return [name for name, _ in columns]


def target_dbs(transaction_id):
    #Decide which databases own a transaction, by its ID number % 3:
    #0 -> Postgres only, 1 -> Mongo only, 2 -> both.
    bucket = int(transaction_id[1:]) % 3
    return bucket in (0, 2), bucket in (1, 2)


def initialize_dbs():
    #Reset both databases and load the CSV, split by Transaction_ID number % 3:
    #0 -> Postgres only, 1 -> Mongo only, 2 -> both. Exact duplicate IDs are skipped.
    with open('Sales_transactions_2022_2025.csv', mode='r', newline='', encoding='utf-8') as csvfile:
        rows = list(csv.DictReader(csvfile))

    columns = create_pg_schema()
    mongo_collection.drop()
    mongo_collection.create_index("Transaction_ID", unique=True)

    seen = set()
    pg_rows = []
    mongo_docs = []
    for row in rows:
        doc = Transaction(**row).model_dump(mode="json")
        if doc["Transaction_ID"] in seen:
            continue
        seen.add(doc["Transaction_ID"])

        in_pg, in_mongo = target_dbs(doc["Transaction_ID"])
        if in_pg:
            pg_rows.append(tuple(doc[c] for c in columns))
        if in_mongo:
            mongo_docs.append(doc)

    placeholders = ", ".join(["%s"] * len(columns))
    pg_cursor.executemany(f"INSERT INTO transactions ({', '.join(columns)}) VALUES ({placeholders});", pg_rows)
    postgres_db.commit()
    mongo_collection.insert_many(mongo_docs)
    print(f"Inserted {len(pg_rows)} rows into Postgres and {len(mongo_docs)} into MongoDB.")
    return


FIELDS = list(Transaction.model_fields)


def fetch_pg():
    #Fetch all transactions from Postgres.
    pg_cursor.execute(f"SELECT {', '.join(FIELDS)} FROM transactions ORDER BY Transaction_ID;")
    rows = [dict(zip(FIELDS, row)) for row in pg_cursor.fetchall()]
    postgres_db.commit()
    return rows


def fetch_mongo():
    return list(mongo_collection.find({}, {"_id": 0}).sort("Transaction_ID"))


def merge_data(pg_rows, mongo_rows):
    #Merge rows from both databases into one list with one row per Transaction_ID.
    merged = {row["Transaction_ID"]: row for row in pg_rows}
    for row in mongo_rows:
        merged.setdefault(row["Transaction_ID"], row)
    return sorted(merged.values(), key=lambda row: row["Transaction_ID"])


def fetch_all():
    #Fetch all transactions from both databases, merged without duplicates.
    return merge_data(fetch_pg(), fetch_mongo())



def main_menu():
    print("")
    print("1) print from pg")
    print("2) print from mongo")
    print("3) print both")
    print("0) Quit")
    return



def print_mongodb():
    
    result = mongo_collection.find({'Transaction_ID':'T02011617'}, {'Transaction_ID':0})
    for row in result:
        print(row)
    return


def print_pg():
    query = "select * from transactions where transaction_id = 'T02011617';"
    pg_cursor.execute(query)
    result = pg_cursor.fetchall()
    for row in result:
        print(row)
    return


def update_pg(doc):
    #Overwrite one transaction row in Postgres (not committed; caller commits).
    assignments = ", ".join(f"{field} = %s" for field in FIELDS)
    values = [doc[field] for field in FIELDS] + [doc["Transaction_ID"]]
    pg_cursor.execute(f"UPDATE transactions SET {assignments} WHERE Transaction_ID = %s;", values)
    return


def update_mongo(doc):
    #Overwrite one transaction document in MongoDB.
    mongo_collection.replace_one({"Transaction_ID": doc["Transaction_ID"]}, doc)
    return


def insert_pg(doc):
    #Insert one transaction row into Postgres (not committed; caller commits).
    placeholders = ", ".join(["%s"] * len(FIELDS))
    pg_cursor.execute(f"INSERT INTO transactions ({', '.join(FIELDS)}) VALUES ({placeholders});",
                      [doc[field] for field in FIELDS])
    return


def insert_mongo(doc):
    #Insert one transaction document into MongoDB.
    mongo_collection.insert_one(doc)
    return


def delete_pg(transaction_id):
    pg_cursor.execute("DELETE FROM transactions WHERE Transaction_ID = %s;", (transaction_id,))
    return


def delete_mongo(transaction_id):
    mongo_collection.delete_one({"Transaction_ID": transaction_id})
    return


def update_transaction(data):
    #Validate edited data and write it synchronously to every database that owns the ID
    #Postgres is committed only after Mongo
    doc = Transaction(**data).model_dump(mode="json")
    in_pg, in_mongo = target_dbs(doc["Transaction_ID"])
    try:
        if in_pg:
            update_pg(doc)
        if in_mongo:
            update_mongo(doc)
        postgres_db.commit()
    except Exception:
        postgres_db.rollback()
        raise
    return


def next_transaction_id():
    #Calculate the next free Transaction_ID: highest existing ID across both databases + 1
    pg_max = pg_cursor.execute("SELECT MAX(Transaction_ID) FROM transactions;").fetchone()[0]
    postgres_db.commit()
    mongo_doc = mongo_collection.find_one({}, {"Transaction_ID": 1}, sort=[("Transaction_ID", -1)])
    mongo_max = mongo_doc["Transaction_ID"] if mongo_doc else None
    highest = max((int(tid[1:]) for tid in (pg_max, mongo_max) if tid), default=0)
    return f"T{highest + 1:08d}"


def create_transaction(data):
    #Give the data a new auto-calculated Transaction_ID, validate it and insert it
    #synchronously into every database that has the ID
    doc = Transaction(**dict(data, Transaction_ID=next_transaction_id())).model_dump(mode="json")
    in_pg, in_mongo = target_dbs(doc["Transaction_ID"])
    try:
        if in_pg:
            insert_pg(doc)
        if in_mongo:
            insert_mongo(doc)
        postgres_db.commit()
    except Exception:
        postgres_db.rollback()
        raise
    return doc["Transaction_ID"]


def delete_transaction(transaction_id):
    #Delete a transaction synchronously from every database that has the ID
    in_pg, in_mongo = target_dbs(transaction_id)
    try:
        if in_pg:
            delete_pg(transaction_id)
        if in_mongo:
            delete_mongo(transaction_id)
        postgres_db.commit()
    except Exception:
        postgres_db.rollback()
        raise
    return




def main():
    #initialize_dbs()
    menu_select = 99
    while (menu_select != "0"):
        main_menu()
        print("What would you like to do? ")
        menu_select = input()
        if menu_select == "1":
            print_pg()
        elif menu_select == "2":
            print_mongodb()
        elif menu_select == "0":
            return
        else:
            print ("Not a valid option.")
    
    
    return



if __name__ == "__main__":
    main()