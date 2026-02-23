# Реализуем код по памяти после прочтения статьи

def levenshtein_distance(str_1, str_2):
    n = len(str_1)
    m = len(str_2)
    if n > m:
        str_1, str_2 = str_2, str_1
        n, m = m, n
    current_row = list(range(n + 1))
    for i in range(1, m + 1):
        previous_row = current_row
        current_row = [i] + [0] * n
        for j in range(1, n + 1):
            insertion_cost = previous_row[j] + 1
            deletion_cost = current_row[j - 1] + 1
            substitution_cost = previous_row[j - 1]
            if str_1[j - 1] != str_2[i - 1]:
                substitution_cost += 1
            current_row[j] = min(
                insertion_cost,
                deletion_cost,
                substitution_cost
            )
    return current_row[n]

#Теперь вторая часть

import os
import time
from docx import Document
from fuzzywuzzy import fuzz, process
import Levenshtein


# ---------- DOCX ----------
def read_docx_text(path):
    doc = Document(path)
    parts = []
    for p in doc.paragraphs:
        t = p.text.strip()
        if t:
            parts.append(t)
    return "\n".join(parts)


# ---------- СВОЙ КОД: расстояние Левенштейна + ratio ----------
def my_levenshtein_distance(a, b):
    if a == b:
        return 0
    if not a:
        return len(b)
    if not b:
        return len(a)

    m = len(b)
    dp = list(range(m + 1))
    for i in range(1, len(a) + 1):
        prev_diag = dp[0]
        dp[0] = i
        ai = a[i - 1]
        for j in range(1, m + 1):
            temp = dp[j]
            cost = 0 if ai == b[j - 1] else 1
            dp[j] = min(
                dp[j] + 1,        # delete
                dp[j - 1] + 1,     # insert
                prev_diag + cost   # replace
            )
            prev_diag = temp
    return dp[m]


def my_ratio_0_100(a, b):
    denom = max(len(a), len(b))
    if denom == 0:
        return 100.0
    dist = my_levenshtein_distance(a, b)
    return (1.0 - dist / denom) * 100.0


# ---------- ВРЕМЯ ----------
def bench(name, fn, a, b, loops):
    _ = fn(a, b)

    t0 = time.perf_counter()
    for _ in range(loops):
        fn(a, b)
    t1 = time.perf_counter()

    avg_us = (t1 - t0) / loops * 1_000_000
    score = fn(a, b)
    print(f"{name:24} score={score:7.2f}   avg={avg_us:10.2f} us")
    return score, avg_us


# ---------- "ТОЧНОСТЬ" (простая метрика) ----------
def accuracy_vs_lev_ratio(methods, pairs):
    base_fn = methods["Levenshtein.ratio (lib)"]
    print("\n=== ТОЧНОСТЬ (средняя ошибка относительно Levenshtein.ratio) ===")
    print("Чем меньше значение, тем ближе метод к «чистому Левенштейну».\n")

    best_name = None
    best_err = None

    for name, fn in methods.items():
        if name == "Levenshtein.ratio (lib)":
            continue

        total = 0.0
        cnt = 0
        for a, b in pairs:
            base = base_fn(a, b)
            val = fn(a, b)
            total += abs(val - base)
            cnt += 1

        avg_err = total / cnt if cnt else 0.0
        print(f"{name:24} avg_abs_error={avg_err:.2f}")

        if best_err is None or avg_err < best_err:
            best_err = avg_err
            best_name = name

    return best_name, best_err


def main():
    print("Укажите пути к двум .docx файлам (в кавычках через скопировать путь).")
    file1 = input("FILE1: ").strip().strip('"')
    file2 = input("FILE2: ").strip().strip('"')

    if not os.path.exists(file1) or not os.path.exists(file2):
        print("\nОШИБКА: один из файлов не найден. Проверьте пути.\n")
        return

    text1 = read_docx_text(file1)
    text2 = read_docx_text(file2)

    print("\nDOCX прочитаны:")
    print("  1:", os.path.basename(file1), "| длина:", len(text1))
    print("  2:", os.path.basename(file2), "| длина:", len(text2))

    LIMIT_FOR_BENCH = 2000
    a = text1[:LIMIT_FOR_BENCH]
    b = text2[:LIMIT_FOR_BENCH]
    print(f"Для скорости сравниваем первые {LIMIT_FOR_BENCH} символов каждого текста.\n")

    LIMIT_FOR_MY = 400
    a_my = a[:LIMIT_FOR_MY]
    b_my = b[:LIMIT_FOR_MY]

    methods = {
        "Levenshtein.ratio (lib)": lambda x, y: Levenshtein.ratio(x, y) * 100.0,
        "fuzz.ratio": lambda x, y: float(fuzz.ratio(x, y)),
        "fuzz.partial_ratio": lambda x, y: float(fuzz.partial_ratio(x, y)),
        "fuzz.token_sort_ratio": lambda x, y: float(fuzz.token_sort_ratio(x, y)),
        "fuzz.token_set_ratio": lambda x, y: float(fuzz.token_set_ratio(x, y)),
        "fuzz.WRatio": lambda x, y: float(fuzz.WRatio(x, y)),
        "MY ratio (lev DP)": lambda x, y: float(my_ratio_0_100(x, y)),
    }


    max_len = max(len(a), len(b))
    if max_len <= 200:
        loops = 5000
    elif max_len <= 2000:
        loops = 800
    else:
        loops = 200

    print("=== СКОРОСТЬ + SCORE (0..100) НА ТЕКСТАХ ИЗ DOCX ===")
    print(f"loops для времени: {loops}\n")

    times = {}
    scores = {}

    for name, fn in methods.items():
        if name == "MY ratio (lev DP)":
            score, avg_us = bench(name, fn, a_my, b_my, max(50, loops // 10))
            print(f"{'':24} (MY сравнивал по {LIMIT_FOR_MY} символов)\n")
        else:
            score, avg_us = bench(name, fn, a, b, loops)

        times[name] = avg_us
        scores[name] = score

    fastest_name = None
    fastest_time = None
    for name, t in times.items():
        if fastest_time is None or t < fastest_time:
            fastest_time = t
            fastest_name = name


    print("\n=== ПРИМЕР ИЗ СТАТЬИ: process.extract / extractOne ===")
    city = ["Москва", "Санкт-Петербург", "Саратов", "Краснодар", "Воронеж", "Омск",
            "Екатеринбург", "Орск", "Красногорск", "Красноярск", "Самара"]
    print("extract('Саратов', limit=2):", process.extract("Саратов", city, limit=2))
    print("extractOne('Краногрск'):", process.extractOne("Краногрск", city))

    pairs_for_accuracy = []


    pairs_for_accuracy.append((a, b))


    pairs_for_accuracy.append(("Привет мир", "Привет мир"))
    pairs_for_accuracy.append(("Привет мир", "Привт кир"))
    pairs_for_accuracy.append(("Привет мир", "Люблю колбасу, Привет мир"))
    pairs_for_accuracy.append(("Привет мир", "Люблю колбасу, привет мир"))
    pairs_for_accuracy.append(("Привет наш мир", "мир наш Привет"))
    pairs_for_accuracy.append(("Привет наш мир", "мир мир наш наш наш ПриВЕт"))
    pairs_for_accuracy.append(("Привет наш мир", "!ПриВЕт, наш мир!"))

    best_acc_name, best_acc_err = accuracy_vs_lev_ratio(methods, pairs_for_accuracy)

if __name__ == "__main__":
    main()

