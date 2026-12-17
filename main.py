"""
Курсова робота: БД «Моделі та базові характеристики мікропроцесорів»
Підключення до PostgreSQL у Docker, запити та фільтри.
Запуск: python main.py
"""
import os
import psycopg2
from psycopg2.extras import RealDictCursor
from tabulate import tabulate

DB_CONFIG = {
    "host":     os.getenv("DB_HOST", "localhost"),
    "port":     int(os.getenv("DB_PORT", "5432")),
    "dbname":   os.getenv("DB_NAME", "cpu_db"),
    "user":     os.getenv("DB_USER", "cpu_user"),
    "password": os.getenv("DB_PASSWORD", "cpu_pass"),
}

BASE_SELECT = """
SELECT p.id,
       m.name              AS maker,
       p.model,
       s.name              AS socket,
       a.name              AS arch,
       p.cores_total       AS cores,
       p.threads,
       p.base_clock_ghz    AS base_ghz,
       p.boost_clock_ghz   AS boost_ghz,
       p.l3_cache_mb       AS l3_mb,
       p.tdp_w             AS tdp_w,
       p.has_igpu          AS igpu,
       p.release_date      AS released,
       p.launch_price_usd  AS price_usd
FROM processors p
JOIN manufacturers      m ON m.id = p.manufacturer_id
JOIN sockets            s ON s.id = p.socket_id
JOIN microarchitectures a ON a.id = p.architecture_id
"""

# Дозволені стовпці для сортування (захист від SQL ін'єкцій)
SORT_COLUMNS = {
    "model": "p.model", "cores": "p.cores_total", "threads": "p.threads",
    "boost": "p.boost_clock_ghz", "base": "p.base_clock_ghz", "l3": "p.l3_cache_mb",
    "tdp": "p.tdp_w", "price": "p.launch_price_usd", "date": "p.release_date",
}


def get_connection():
    return psycopg2.connect(**DB_CONFIG)


def run_query(sql, params=None):
    """Виконує SELECT і повертає список словників."""
    with get_connection() as conn:
        with conn.cursor(cursor_factory=RealDictCursor) as cur:
            cur.execute(sql, params or ())
            return cur.fetchall()


def show(rows, title=""):
    if title:
        print(f"\n>>> {title}")
    if not rows:
        print("Нічого не знайдено.")
        return
    print(tabulate(rows, headers="keys", tablefmt="psql"))
    print(f"Знайдено записів: {len(rows)}")


# Універсальний фільтр (комбінація будь яких умов)

def search_processors(maker=None, socket=None, min_cores=None, min_threads=None,
                      max_tdp=None, min_boost=None, min_l3=None, max_price=None,
                      min_price=None, has_igpu=None, year_from=None, year_to=None,
                      memory_type=None, name_like=None,
                      order_by="model", descending=False, limit=None):
    where, params = [], []

    def add(cond, value):
        where.append(cond)
        params.append(value)

    if maker:       add("m.name ILIKE %s", maker)
    if socket:      add("s.name ILIKE %s", socket)
    if min_cores:   add("p.cores_total >= %s", min_cores)
    if min_threads: add("p.threads >= %s", min_threads)
    if max_tdp:     add("p.tdp_w <= %s", max_tdp)
    if min_boost:   add("p.boost_clock_ghz >= %s", min_boost)
    if min_l3:      add("p.l3_cache_mb >= %s", min_l3)
    if max_price:   add("p.launch_price_usd <= %s", max_price)
    if min_price:   add("p.launch_price_usd >= %s", min_price)
    if has_igpu is not None: add("p.has_igpu = %s", has_igpu)
    if year_from:   add("EXTRACT(YEAR FROM p.release_date) >= %s", year_from)
    if year_to:     add("EXTRACT(YEAR FROM p.release_date) <= %s", year_to)
    if memory_type: add("p.memory_type ILIKE %s", f"%{memory_type}%")
    if name_like:   add("p.model ILIKE %s", f"%{name_like}%")

    sql = BASE_SELECT
    if where:
        sql += " WHERE " + " AND ".join(where)
    column = SORT_COLUMNS.get(order_by, "p.model")
    sql += f" ORDER BY {column} {'DESC' if descending else 'ASC'}"
    if limit:
        sql += " LIMIT %s"
        params.append(limit)
    return run_query(sql, params)


# Готові запити для демонстрації в курсовій

def all_processors():
    return run_query(BASE_SELECT + " ORDER BY m.name, p.model")


def top_by_boost(n=5):
    return run_query(BASE_SELECT + " ORDER BY p.boost_clock_ghz DESC, p.model LIMIT %s", (n,))


def most_efficient(n=5):
    """Потоків на 1 Вт TDP, простий показник енергоефективності."""
    sql = """
    SELECT m.name AS maker, p.model, p.threads, p.tdp_w,
           ROUND(p.threads::numeric / p.tdp_w, 3) AS threads_per_watt
    FROM processors p JOIN manufacturers m ON m.id = p.manufacturer_id
    ORDER BY threads_per_watt DESC LIMIT %s
    """
    return run_query(sql, (n,))


def price_per_core(n=20):
    sql = """
    SELECT p.model, p.cores_total AS cores, p.launch_price_usd AS price_usd,
           ROUND(p.launch_price_usd / p.cores_total, 2) AS usd_per_core
    FROM processors p ORDER BY usd_per_core ASC LIMIT %s
    """
    return run_query(sql, (n,))


def stats_by_maker():
    sql = """
    SELECT m.name AS maker,
           COUNT(*)                          AS models,
           ROUND(AVG(p.cores_total), 1)      AS avg_cores,
           ROUND(AVG(p.boost_clock_ghz), 2)  AS avg_boost_ghz,
           ROUND(AVG(p.tdp_w), 0)            AS avg_tdp_w,
           ROUND(AVG(p.launch_price_usd), 0) AS avg_price_usd,
           MAX(p.l3_cache_mb)                AS max_l3_mb
    FROM processors p JOIN manufacturers m ON m.id = p.manufacturer_id
    GROUP BY m.name ORDER BY m.name
    """
    return run_query(sql)


def count_by_socket():
    sql = """
    SELECT s.name AS socket, COUNT(p.id) AS models
    FROM sockets s LEFT JOIN processors p ON p.socket_id = s.id
    GROUP BY s.name ORDER BY models DESC
    """
    return run_query(sql)


def hybrid_processors():
    return run_query(BASE_SELECT + " WHERE p.e_cores > 0 ORDER BY p.cores_total DESC")


def sources_for_processor(model):
    sql = """
    SELECT p.model, src.name AS source, src.url
    FROM processors p
    JOIN processor_sources ps ON ps.processor_id = p.id
    JOIN sources src          ON src.id = ps.source_id
    WHERE p.model ILIKE %s ORDER BY src.name
    """
    return run_query(sql, (f"%{model}%",))


def all_sources():
    sql = """
    SELECT src.id, src.name, COUNT(ps.processor_id) AS processors_linked, src.url
    FROM sources src LEFT JOIN processor_sources ps ON ps.source_id = src.id
    GROUP BY src.id, src.name, src.url ORDER BY src.id
    """
    return run_query(sql)


# Консольне меню

def ask(prompt, cast=str):
    raw = input(f"{prompt} (Enter, щоб пропустити): ").strip()
    if not raw:
        return None
    try:
        return cast(raw)
    except ValueError:
        print("  Невірне значення, пропущено.")
        return None


def ask_bool(prompt):
    raw = input(f"{prompt} [y/n, Enter, якщо не важливо]: ").strip().lower()
    if raw in ("y", "yes", "т", "так"):
        return True
    if raw in ("n", "no", "н", "ні"):
        return False
    return None


def interactive_filter():
    print("\nВведіть умови фільтра:")
    rows = search_processors(
        maker=ask("Виробник (Intel/AMD)"),
        socket=ask("Сокет (напр. AM5, LGA1700)"),
        min_cores=ask("Мін. кількість ядер", int),
        min_threads=ask("Мін. кількість потоків", int),
        max_tdp=ask("Макс. TDP, Вт", int),
        min_boost=ask("Мін. boost частота, ГГц", float),
        min_l3=ask("Мін. L3 кеш, МБ", int),
        min_price=ask("Мін. ціна, $", float),
        max_price=ask("Макс. ціна, $", float),
        has_igpu=ask_bool("Вбудована графіка"),
        year_from=ask("Рік виходу від", int),
        year_to=ask("Рік виходу до", int),
        memory_type=ask("Тип пам'яті (DDR4/DDR5)"),
        name_like=ask("Частина назви моделі"),
        order_by=ask("Сортувати за (model/cores/threads/boost/base/l3/tdp/price/date)") or "model",
        descending=bool(ask_bool("Сортувати за спаданням")),
    )
    show(rows, "Результат фільтрації")


MENU = """
БД «Мікропроцесори»

 1. Усі процесори
 2. Гнучкий фільтр (комбінація умов)
 3. Топ 5 за boost частотою
 4. Топ 5 за енергоефективністю (потоків на Вт)
 5. Ціна за одне ядро
 6. Статистика за виробниками
 7. Кількість моделей за сокетами
 8. Гібридні процесори (P+E ядра)
 9. Джерела інформації для моделі
10. Перелік усіх джерел
 0. Вихід
"""


def main():
    try:
        get_connection().close()
    except psycopg2.OperationalError as e:
        print("Не вдалося підключитися до БД. Перевірте, що Docker контейнер запущений.\n", e)
        return

    while True:
        print(MENU)
        choice = input("Ваш вибір: ").strip()
        if choice == "1":    show(all_processors(), "Усі процесори")
        elif choice == "2":  interactive_filter()
        elif choice == "3":  show(top_by_boost(5), "Топ 5 за boost частотою")
        elif choice == "4":  show(most_efficient(5), "Енергоефективність")
        elif choice == "5":  show(price_per_core(), "Ціна за ядро")
        elif choice == "6":  show(stats_by_maker(), "Статистика за виробниками")
        elif choice == "7":  show(count_by_socket(), "Моделі за сокетами")
        elif choice == "8":  show(hybrid_processors(), "Гібридні процесори")
        elif choice == "9":  show(sources_for_processor(input("Модель (напр. 7600X): ")), "Джерела")
        elif choice == "10": show(all_sources(), "Джерела інформації")
        elif choice == "0":  break
        else: print("Невідомий пункт меню.")


if __name__ == "__main__":
    main()
