from datetime import date

from .db import connect, init_db


def seed(conn):
    init_db(conn)
    conn.executescript(
        """
        INSERT INTO firm (id, name, country, locale) VALUES
            (1, 'Harper & Cole LLP', 'US', 'en_US'),
            (2, 'Byrne Solicitors', 'IE', 'en_IE');
        INSERT INTO user (id, firm_id, name, hourly_rate) VALUES
            (1, 1, 'Dana Harper', 350.0),
            (2, 1, 'Sam Cole', 215.5),
            (3, 2, 'Aoife Byrne', 280.0);
        INSERT INTO client (id, firm_id, name, email) VALUES
            (1, 1, 'Acme Corp', 'legal@acme.test'),
            (2, 1, 'Jordan Reyes', 'jordan@example.test'),
            (3, 2, 'Murphy Haulage Ltd', 'accounts@murphy.test');
        """
    )
    today = date.today().isoformat()
    conn.executemany(
        "INSERT INTO matter (firm_id, client_id, title, opened_on) VALUES (?, ?, ?, ?)",
        [(1, 1, "Acme v. Widgetco", today), (1, 2, "Reyes estate", today), (2, 3, "Murphy lease dispute", today)],
    )
    conn.commit()


if __name__ == "__main__":
    c = connect()
    seed(c)
    print("seeded ledgerly.db")
