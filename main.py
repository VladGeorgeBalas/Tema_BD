from flask import Flask, session, request, redirect, url_for, render_template_string
from dotenv import load_dotenv
from pyodbc import connect

# conectare la baza de date, la pornirea server-ului
state = {}

load_dotenv()
try:
    """
    # conectare la server-ul de pe desktop
    conn = connect(
        "Driver={ODBC Driver 18 for SQL Server};"
        "Server=127.0.0.0,1433;"
        "Database=proiect;"
        "Uid=sa;Pwd=My_SqL_pAsSwOrD;"
        "Encrypt=yes;TrustServerCertificate=yes;"
    )"""

    # connectare la server-ul de pe laptop
    conn = connect(
        "Driver={ODBC Driver 18 for SQL Server};"
        "Server=127.0.0.1,1433;"
        "Database=proiect;"
        "Uid=sa;Pwd=My_PaSsWoRd_SqL1;"
        "Encrypt=yes;TrustServerCertificate=yes;"
    )
except Exception as e:
    state["connected"] = False
    state["error"] = str(e)
else:
    state["connected"] = True

app = Flask(__name__)
app.secret_key = b'_5#y2L"F4Q8z\n\xec]/'


def require_login():
    return "username" in session


def require_admin():
    return session.get("role") == "admin"


def layout(title, body, error=None, msg=None):
    return render_template_string(
        """
<!doctype html>
<html>
<head>
  <meta charset="utf-8">
  <title>{{ title }}</title>
</head>
<body>
  {% if session.get('username') %}
    <div style="margin-bottom:10px;">
      <b>Logat:</b> {{ session.get('username') }} ({{ session.get('role') }}) |
      <a href="{{ url_for('dashboard') }}">Dashboard</a> |
      <a href="{{ url_for('cladiri') }}">Clădiri</a> |
      <a href="{{ url_for('sali') }}">Săli</a> |
      <a href="{{ url_for('spectacole') }}">Spectacole</a> |
      <a href="{{ url_for('ocupare') }}">Ocupare</a> |
      <a href="{{ url_for('adauga') }}">Adaugă spectacol</a> |
      {% if session.get('role') == 'admin' %}
        <a href="{{ url_for('admin') }}">Admin</a> |
      {% endif %}
      <form method="post" action="{{ url_for('logout') }}" style="display:inline;">
        <button type="submit">Logout</button>
      </form>
    </div>
    <hr>
  {% endif %}

  {% if error %}<p style="color:red;">{{ error }}</p>{% endif %}
  {% if msg %}<p style="color:green;">{{ msg }}</p>{% endif %}

  {{ body|safe }}
</body>
</html>
        """,
        title=title,
        body=body,
        error=error,
        msg=msg,
        session=session
    )


LOGIN_TEMPLATE = """
<!doctype html>
<html>
  <head><meta charset="utf-8"><title>Login</title></head>
  <body>
    <h1>Login</h1>
    {% if error %}<p style="color:red;">{{ error }}</p>{% endif %}
    <form method="post" action="{{ url_for('index') }}">
      <label>User:</label><br>
      <input type="text" name="username" required><br><br>
      <label>Parola:</label><br>
      <input type="password" name="password" required><br><br>
      <button type="submit">Login</button>
    </form>
  </body>
</html>
"""


# Pagina de logare care salveaza in cookie-uri user-ul curent
# Aici se arunca si eroarea in caz de neconectare
@app.route("/", methods=["GET", "POST"])
def index():
    if not state.get("connected", False):
        return "Nu merge (problema la conectare DB): " + state.get("error", "fara detalii")

    if request.method == "GET":
        if "username" in session:
            return redirect(url_for("dashboard"))
        return render_template_string(LOGIN_TEMPLATE, error=None)

    # POST login
    username = request.form.get("username", "").strip()
    password = request.form.get("password", "").strip()

    if not username or not password:
        return render_template_string(LOGIN_TEMPLATE, error="Completează user și parola!")

    cursor = conn.cursor()

    # admin?
    cursor.execute(
        "SELECT [user] FROM Administrator WHERE [user] = ? AND parola = ?",
        (username, password)
    )
    row = cursor.fetchone()
    if row:
        session["username"] = row[0]
        session["role"] = "admin"
        return redirect(url_for("dashboard"))

    # artist?
    cursor.execute(
        "SELECT id_artist, [user] FROM Artist WHERE [user] = ? AND parola = ?",
        (username, password)
    )
    row = cursor.fetchone()
    if row:
        session["username"] = row[1]
        session["role"] = "artist"
        session["id_artist"] = int(row[0])
        return redirect(url_for("dashboard"))

    return render_template_string(LOGIN_TEMPLATE, error="User sau parolă greșită!")


# Delogare
@app.route("/logout", methods=["POST"])
def logout():
    session.pop("username", None)
    session.pop("role", None)
    session.pop("id_artist", None)
    return redirect(url_for("index"))


# dashboard separabil pe rol, in functie de cine e logat
@app.route("/dashboard", methods=["GET"])
def dashboard():
    if not state.get("connected", False):
        return "Nu merge (problema la conectare DB): " + state.get("error", "fara detalii")
    if not require_login():
        return redirect(url_for("index"))

    if (session.get('role') == 'artist'):
        cursor = conn.cursor()

        # Interogare simpla 6
        cursor.execute("""
                       select titlu, data, ora_start, ora_final
                       from Artist
                                join ArtistSpectacol on Artist.id_artist = ArtistSpectacol.id_artist
                                join Spectacol on ArtistSpectacol.id_spectacol = Spectacol.id_spectacol
                       where [user] = ?
                       """, session.get('username'))
        rows = cursor.fetchall()

        li = "".join(f"""
                  <tr>
                    <td>{r[0]}</td>
                    <td>{r[1]}</td>
                    <td>{r[2]}</td>
                    <td>{r[3]}</td>
                  </tr>
                  """ for r in rows)

        li = """<h3> Spectacolele tale </h3> <table border="1" cellpadding="6">        <tr>
          <th> Titlu </th>
          <th> Data </th>
          <th> Ora Start </th>
          <th> Ora Final </th>
        </tr>""" + li + "</table>"

        artisti = ""
        cladiri = ""
        sali = ""
    else:
        from datetime import datetime
        from dateutil.relativedelta import relativedelta

        today = datetime.today().date()
        six_months_ago = today - relativedelta(months=6)

        cursor = conn.cursor()

        # Interogare complex 1
        cursor.execute("""
                       select count(titlu), count(distinct [user]), count(distinct CladireDeSpectacole.nume)
                       from Spectacol
                                join SalaDeSpectacole on Spectacol.id_sala = SalaDeSpectacole.id_sala
                                join CladireDeSpectacole on SalaDeSpectacole.id_cladire = CladireDeSpectacole.id_cladire
                                join ArtistSpectacol on Spectacol.id_spectacol = ArtistSpectacol.id_spectacol
                                join Artist on ArtistSpectacol.id_artist = Artist.id_artist
                       where Spectacol.data > ?
                         and Spectacol.data < ?
                       """, (six_months_ago, datetime.today().strftime('%Y-%m-%d')))
        rows = cursor.fetchone()

        li = f"""<th>{rows[0]}</th><th>{rows[1]}</th><th>{rows[2]}</th>"""

        li = """<h3> Resurse folosite in ultimele 6 luni </h3> <table border="1" cellpadding="6">        <tr>
                 <th> Spectacole </th>
                 <th> Artisti </th>
                 <th> Cladiri </th>
               </tr><tr>""" + li + "</tr></table>"

        # Interogare complex 2
        cursor.execute("""
                       select nume, prenume
                       from Artist
                       where [user] not in (
                           select [user]
                           from Spectacol join ArtistSpectacol on Spectacol.id_spectacol = ArtistSpectacol.id_spectacol
                           join Artist on ArtistSpectacol.id_artist = Artist.id_artist
                           where Spectacol.data
                           > ?
                         and Spectacol.data
                           < ?
                           )
                       """, (six_months_ago, datetime.today().strftime('%Y-%m-%d')))
        rows = cursor.fetchall()

        artisti = "".join(f"""
                  <tr>
                    <td>{r[0]}</td>
                    <td>{r[1]}</td>
                  </tr>
                  """ for r in rows)

        artisti = """<h3> Artisti fara activitate in ultimele 6 luni </h3> <table border="1" cellpadding="6">        <tr>
                 <th> Nume </th>
                 <th> prenume </th>
                </tr><tr>""" + artisti + "</tr></table>"

        # Interogare complex 3
        cursor.execute("""
                       select Sursa.nume
                       from CladireDeSpectacole Sursa
                                join SalaDeSpectacole on Sursa.id_cladire = SalaDeSpectacole.id_cladire
                       group by Sursa.nume
                       having (count(SalaDeSpectacole.numar_sala) * 0.6) >
                              (select count(distinct SaliFolosite.numar_sala) as utilizare
                               from Spectacol
                                        join SalaDeSpectacole SaliFolosite on Spectacol.id_sala = SaliFolosite.id_sala
                                        join CladireDeSpectacole CladiriFolosite
                                             on SaliFolosite.id_cladire = CladiriFolosite.id_cladire
                               where CladiriFolosite.nume = Sursa.nume
                                 and Spectacol.data > ?
                                 and Spectacol.data < ?)
                       """, (six_months_ago, datetime.today().strftime('%Y-%m-%d')))
        rows = cursor.fetchall()

        cladiri = "".join(f"""
                          <tr>
                            <td>{r[0]}</td>
                          </tr>
                          """ for r in rows)

        cladiri = """<h3> Cladiri subutilizate ( > 60% ) in ultimele 6 luni </h3> <table border="1" cellpadding="6">        <tr>
                         <th> Nume </th>
                        </tr><tr>""" + cladiri + "</tr></table>"

        # Interogare complex 4
        cursor.execute("""
                       select c.nume, s.numar_sala
                       FROM SalaDeSpectacole s
                                JOIN CladireDeSpectacole c ON s.id_cladire = c.id_cladire
                                LEFT JOIN Spectacol sp ON s.id_sala = sp.id_sala
                       where sp.data > ?
                         and sp.data < ?
                       GROUP BY c.nume, s.numar_sala
                       HAVING AVG(sp.rata_ocupare) < 0.5
                       union
                       select (select nume from CladireDeSpectacole where id_cladire = sl.id_cladire), sl.numar_sala
                       from SalaDeSpectacole sl
                       where sl.id_sala not in (select id_sala
                                                from Spectacol
                                                where Spectacol.data > ?
                                                  and Spectacol.data < ?)
                       """, (six_months_ago, datetime.today().strftime('%Y-%m-%d'), six_months_ago, datetime.today().strftime('%Y-%m-%d')))
        rows = cursor.fetchall()

        sali = "".join(f"""
                                  <tr>
                                    <td>{r[0]}</td>
                                    <td>{r[1]}</td>
                                  </tr>
                                  """ for r in rows)

        sali = """<h3> Sali sub- sau neutilizate in ultimele 6 luni </h3> <table border="1" cellpadding="6">        <tr>
                                 <th> Cladire </th>
                                 <th> Sala </th>
                                </tr><tr>""" + sali + "</tr></table>"

    body = f"""
      <h1>Hello {session.get('username')}!</h1>
      <p>Rol: <b>{session.get('role')}</b></p>
      
      {li}
      
      {artisti}
      
      {cladiri}
      
      {sali}

      <h2>Utilizator</h2>
      <ul>
        <li><a href="{url_for('cladiri')}">Cladiri inchiriate</a></li>
        <li><a href="{url_for('sali')}">Sali de spectacol</a></li>
        <li><a href="{url_for('spectacole')}">Spectacole</a></li>
        <li><a href="{url_for('ocupare')}">Program Sala</a></li>
        <li><a href="{url_for('adauga')}">Programare spectacole</a></li>
      </ul>

      {"<h2>Admin</h2><p><a href='" + url_for('admin') + "'>Dashboard admin</a></p>" if require_admin() else ""}
    """
    return layout("Dashboard", body)


# utilizatorul gaseste toate cladirile de spectacol
@app.route("/cladiri", methods=["GET"])
def cladiri():
    if not require_login():
        return redirect(url_for("index"))

    cursor = conn.cursor()
    cursor.execute("SELECT nume, strada, numar FROM CladireDeSpectacole")
    rows = cursor.fetchall()

    li = "".join(f"""<tr>
                 <td><a href="{url_for('spectacole_cladire', nume_cladire=r[0])}">{r[0]}</a></td>
                 <td>{r[1]} {r[2]}</td>
                 </tr>""" for r in rows)
    body = f"""
      <h2>Clădiri</h2>
      <table border="1" cellpadding="6">
        <tr>
          <th> Nume </th>
          <th> Adresa </th>
        </tr>
        {li}
      </table>
      <a href="{url_for('dashboard')}">Înapoi</a>
    """
    return layout("Clădiri", body)


@app.route("/spectacole_cladire", methods=["GET"])
def spectacole_cladire():
    if not require_login():
        return redirect(url_for("index"))

    nume_cladire = request.args.get("nume_cladire", "").strip()

    cursor = conn.cursor()

    # Interogare simpla 5
    cursor.execute("""
                   SELECT titlu, data, ora_start, ora_final
                   from CladireDeSpectacole
                            join SalaDeSpectacole on CladireDeSpectacole.id_cladire = SalaDeSpectacole.id_cladire
                            join Spectacol on SalaDeSpectacole.id_sala = Spectacol.id_sala
                   where CladireDeSpectacole.nume = ?
                   """, nume_cladire)
    rows = cursor.fetchall()

    li = "".join(f"""
                <tr>
                  <td>{r[0]}</td>
                  <td>{r[1]}</td>
                  <td>{r[2]}</td>
                  <td>{r[3]}</td>
                </tr
                """ for r in rows)

    body = f"""
      <h2>Clădiri</h2>
      <table border="1" cellpadding="6">
        <tr>
          <th> Titlu </th>
          <th> Data </th>
          <th> Ora Start </th>
          <th> Ora Final </th>
        </tr>
        {li}
      </table>
      <a href="{url_for('dashboard')}">Înapoi</a>
    """

    return layout(nume_cladire, body=body)


# utilizatorul gaseste salile la cladirea dorita
@app.route("/sali", methods=["GET"])
def sali():
    if not require_login():
        return redirect(url_for("index"))

    nume_cladire = request.args.get("nume_cladire", "").strip()
    rows = None
    if nume_cladire:
        cursor = conn.cursor()

        # Interogare simpla 1
        cursor.execute(
            """
            SELECT s.numar_sala
            FROM CladireDeSpectacole c
                     JOIN SalaDeSpectacole s ON c.id_cladire = s.id_cladire
            WHERE c.nume = ?
            """,
            (nume_cladire,)
        )
        rows = cursor.fetchall()

    result_html = ""
    if rows is not None:
        li = "".join(f"<li>{r[0]}</li>" for r in rows)
        result_html = f"<h3>Rezultat</h3><ul>{li}</ul>"

    body = f"""
      <h2>Săli la o clădire</h2>
      <form method="get">
        <label>Nume clădire:</label><br>
        <input name="nume_cladire" value="{nume_cladire}" required>
        <button type="submit">Caută</button>
      </form>
      {result_html}
      <a href="{url_for('dashboard')}">Înapoi</a>
    """
    return layout("Săli", body)


# se gasesc toate zilele si orele cand sala este luata
@app.route("/ocupare", methods=["GET"])
def ocupare():
    if not require_login():
        return redirect(url_for("index"))

    nume_cladire = request.args.get("nume_cladire", "").strip()
    numar_sala = request.args.get("numar_sala", "").strip()
    rows = None

    if nume_cladire and numar_sala:
        cursor = conn.cursor()

        # Interogare simpla 2
        cursor.execute(
            """
            SELECT sp.data, sp.ora_start, sp.ora_final
            FROM Spectacol sp
                     JOIN SalaDeSpectacole s ON sp.id_sala = s.id_sala
                     JOIN CladireDeSpectacole c ON s.id_cladire = c.id_cladire
            WHERE s.numar_sala = ?
              AND c.nume = ?
            """,
            (numar_sala, nume_cladire)
        )
        rows = cursor.fetchall()

    table = ""
    if rows is not None:
        trs = "".join(f"<tr><td>{r[0]}</td><td>{r[1]}</td><td>{r[2]}</td></tr>" for r in rows)
        table = f"""
          <h3>Intervale ocupate</h3>
          <table border="1" cellpadding="6">
            <tr><th>Data</th><th>Start</th><th>Final</th></tr>
            {trs}
          </table>
        """

    body = f"""
      <h2>Ocupare sală</h2>
      <form method="get">
        <label>Clădire:</label><br>
        <input name="nume_cladire" value="{nume_cladire}" required><br><br>

        <label>Sală (numar_sala):</label><br>
        <input name="numar_sala" value="{numar_sala}" required><br><br>

        <button type="submit">Caută</button>
      </form>
      {table}
      <a href="{url_for('dashboard')}">Înapoi</a>
    """
    return layout("Ocupare", body)


# insereaza un spectacol + adaugam spectacolul artistului in functie de user
@app.route("/adauga", methods=["GET", "POST"])
def adauga():
    if not require_login():
        return redirect(url_for("index"))

    if request.method == "GET":
        body = f"""
          <h2>Adaugă spectacol</h2>
          <form method="post">
            <label>Clădire:</label><br>
            <input name="nume_cladire" required><br><br>

            <label>Sală (numar_sala):</label><br>
            <input name="numar_sala" required><br><br>

            <label>Titlu:</label><br>
            <input name="titlu" required><br><br>

            <label>Data (YYYY-MM-DD):</label><br>
            <input name="data" placeholder="2007-01-12" required><br><br>

            <label>Ora start (HH:MM):</label><br>
            <input name="ora_start" placeholder="22:00" required><br><br>

            <label>Ora final (HH:MM):</label><br>
            <input name="ora_final" placeholder="23:00" required><br><br>

            <label>Rating:</label><br>
            <select name="rating_varsta" required>
              <option>3+</option>
              <option>8+</option>
              <option selected>12+</option>
              <option>18+</option>
            </select><br><br>

            <button type="submit">Adaugă</button>
          </form>
          <a href="{url_for('dashboard')}">Înapoi</a>
        """
        return layout("Adaugă", body)

    # POST
    nume_cladire = request.form.get("nume_cladire", "").strip()
    numar_sala = request.form.get("numar_sala", "").strip()
    titlu = request.form.get("titlu", "").strip()
    data = request.form.get("data", "").strip()  # YYYY-MM-DD
    ora_start = request.form.get("ora_start", "").strip()
    ora_final = request.form.get("ora_final", "").strip()
    rating = request.form.get("rating_varsta", "").strip()

    if not (nume_cladire and numar_sala and titlu and data and ora_start and ora_final and rating):
        return layout("Adaugă", "<p>Completează toate câmpurile.</p>", error="Date incomplete")

    cursor = conn.cursor()

    # Insert 1
    # Interogare simpla 3
    cursor.execute(
        """
        INSERT INTO Spectacol (titlu, ora_start, data, ora_final, rating_varsta, id_sala)
        VALUES (?, ?, ?, ?, ?, (SELECT TOP 1 s.id_sala
                                FROM SalaDeSpectacole s
                                         JOIN CladireDeSpectacole c ON s.id_cladire = c.id_cladire
                                WHERE s.numar_sala = ?
                                  AND c.nume = ?
                                ORDER BY s.id_sala))
        """,
        (titlu, ora_start, data, ora_final, rating, numar_sala, nume_cladire)
    )

    if session.get("role") == "artist":
        # Insert 2
        cursor.execute(
            """
            INSERT INTO ArtistSpectacol (id_artist, id_spectacol)
            VALUES ((SELECT id_artist FROM Artist WHERE [user] = ?),
                   (SELECT TOP 1 id_spectacol
                       FROM Spectacol
                       WHERE titlu = ? AND data = ? AND ora_start = ? AND ora_final = ?
                       ORDER BY id_spectacol DESC)
                )
            """,
            (session.get("username"), titlu, data, ora_start, ora_final)
        )

    conn.commit()

    body = f"""
      <h2>Adaugă spectacol</h2>
      <p>OK: Spectacol adăugat.</p>
      <a href="{url_for('dashboard')}">Înapoi</a>
    """
    return layout("Adaugă", body, msg="Adăugat cu succes")


# lista spectacole + artisti
@app.route("/spectacole", methods=["GET"])
def spectacole():
    if not require_login():
        return redirect(url_for("index"))

    cursor = conn.cursor()
    cursor.execute("SELECT titlu, ora_start, data, id_spectacol FROM Spectacol")
    rows = cursor.fetchall()

    trs = ""
    for r in rows:
        id_s = r[3]
        link_art = url_for("artistii", id_spectacol=id_s)
        delete_cell = "-"
        if require_admin():
            delete_cell = f"""
              <form method="post" action="{url_for('delete_spectacol')}" style="margin:0">
                <input type="hidden" name="id_spectacol" value="{id_s}">
                <button type="submit">Delete</button>
              </form>
            """
        trs += f"""
          <tr>
            <td>{r[0]}</td>
            <td>{r[1]}</td>
            <td>{r[2]}</td>
            <td>{id_s}</td>
            <td><a href="{link_art}">Vezi artiști</a></td>
            <td>{delete_cell}</td>
          </tr>
        """

    body = f"""
      <h2>Spectacole</h2>
      <table border="1" cellpadding="6">
        <tr><th>Titlu</th><th>Ora start</th><th>Data</th><th>ID</th><th>Artiști</th><th>Delete</th></tr>
        {trs}
      </table>
      <a href="{url_for('dashboard')}">Înapoi</a>
    """
    return layout("Spectacole", body)


@app.route("/artistii/<int:id_spectacol>", methods=["GET"])
def artistii(id_spectacol):
    if not require_login():
        return redirect(url_for("index"))

    cursor = conn.cursor()

    # Interogare simpla 4
    cursor.execute(
        """
        SELECT a.nume, a.prenume
        FROM Spectacol sp
                 JOIN ArtistSpectacol asp ON sp.id_spectacol = asp.id_spectacol
                 JOIN Artist a ON asp.id_artist = a.id_artist
        WHERE sp.id_spectacol = ?
        """,
        (id_spectacol,)
    )
    rows = cursor.fetchall()

    li = "".join(f"<li>{r[0]} {r[1]}</li>" for r in rows) or "<li>(niciun artist)</li>"
    body = f"""
      <h2>Artiști pentru spectacolul ID = {id_spectacol}</h2>
      <ul>{li}</ul>
      <a href="{url_for('spectacole')}">Înapoi</a>
    """
    return layout("Artiști", body)


@app.route("/delete", methods=["POST"])
def delete_spectacol():
    if not require_login():
        return redirect(url_for("index"))
    if not require_admin():
        return "Forbidden", 403

    id_spectacol = int(request.form.get("id_spectacol", "0"))
    cursor = conn.cursor()

    # Delete 1
    cursor.execute("DELETE FROM Spectacol WHERE id_spectacol = ?", (id_spectacol,))
    conn.commit()
    return redirect(url_for("spectacole"))


# dashboard admin: angajare / concediere / ajustare salariu / GDPR delete
@app.route("/admin", methods=["GET"])
def admin():
    if not require_login():
        return redirect(url_for("index"))
    if not require_admin():
        return "Forbidden", 403

    body = f"""
      <h2>Dashboard admin</h2>

      <h3>Angajare</h3>
      <form method="post" action="{url_for('admin_angajare')}">
        <input name="nume" placeholder="nume" required>
        <input name="prenume" placeholder="prenume" required>
        <input name="rata_ora" placeholder="rata_ora" required>
        <input name="procent" placeholder="procent_venituri" required>
        <input name="email" placeholder="email">
        <input name="telefon" placeholder="numar_telefon" required>
        <input name="user" placeholder="user" required>
        <input name="parola" placeholder="parola" required>
        <button type="submit">Angajează</button>
      </form>

      <h3>Concediere</h3>
      <form method="post" action="{url_for('admin_concediere')}">
        <input name="nume" placeholder="nume" required>
        <input name="prenume" placeholder="prenume" required>
        <button type="submit">Setează rata=0 și procent=0</button>
      </form>

      <h3>Ajustare salariu</h3>
      <form method="post" action="{url_for('admin_ajustare')}">
        <input name="nume" placeholder="nume" required>
        <input name="prenume" placeholder="prenume" required>
        <input name="rata_ora" placeholder="rata_ora" required>
        <input name="procent" placeholder="procent_venituri" required>
        <button type="submit">Ajustează</button>
      </form>

      <h3>GDPR delete</h3>
      <form method="post" action="{url_for('admin_gdpr_delete')}">
        <input name="nume" placeholder="nume" required>
        <input name="prenume" placeholder="prenume" required>
        <button type="submit">Șterge artist</button>
      </form>

      <a href="{url_for('dashboard')}">Înapoi</a>
    """
    return layout("Admin", body)


@app.route("/admin/angajare", methods=["POST"])
def admin_angajare():
    if not require_login() or not require_admin():
        return "Forbidden", 403

    cursor = conn.cursor()

    # Insert 3
    cursor.execute(
        """
        INSERT INTO Artist (nume, prenume, rata_ora, procent_venituri, email, numar_telefon, [ user], parola)
        VALUES (?, ?, ?, ?, ?, ?, ?, ?)
        """,
        (
            request.form.get("nume"),
            request.form.get("prenume"),
            request.form.get("rata_ora"),
            request.form.get("procent"),
            request.form.get("email", ""),
            request.form.get("telefon"),
            request.form.get("user"),
            request.form.get("parola"),
        )
    )
    conn.commit()
    return redirect(url_for("admin"))


@app.route("/admin/concediere", methods=["POST"])
def admin_concediere():
    if not require_login() or not require_admin():
        return "Forbidden", 403

    cursor = conn.cursor()

    # Update 1
    cursor.execute(
        """
        UPDATE Artist
        SET rata_ora         = 0,
            procent_venituri = 0.0
        WHERE nume = ?
          AND prenume = ?
        """,
        (request.form.get("nume"), request.form.get("prenume"))
    )
    conn.commit()
    return redirect(url_for("admin"))


@app.route("/admin/ajustare", methods=["POST"])
def admin_ajustare():
    if not require_login() or not require_admin():
        return "Forbidden", 403

    cursor = conn.cursor()

    # Update 2
    cursor.execute(
        """
        UPDATE Artist
        SET rata_ora         = ?,
            procent_venituri = ?
        WHERE nume = ?
          AND prenume = ?
        """,
        (
            request.form.get("rata_ora"),
            request.form.get("procent"),
            request.form.get("nume"),
            request.form.get("prenume"),
        )
    )
    conn.commit()
    return redirect(url_for("admin"))


@app.route("/admin/gdpr_delete", methods=["POST"])
def admin_gdpr_delete():
    if not require_login() or not require_admin():
        return "Forbidden", 403

    cursor = conn.cursor()

    # Delete 2
    cursor.execute(
        """
        DELETE
        FROM Artist
        WHERE nume = ?
          AND prenume = ?
        """,
        (request.form.get("nume"), request.form.get("prenume"))
    )
    conn.commit()
    return redirect(url_for("admin"))


if __name__ == "__main__":
    app.run(debug=True)
