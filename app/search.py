"""Transparent bilingual concept embeddings and exact vector search."""

import hashlib
import math
import re
import unicodedata

import sqlite_vec

from .extract import PATTERN

ALIASES = {
    "invoice": "invoice faktura faktury fakturze fakturę",
    "deadline": "due deadline payable termin wymagalności płatności",
    "date": "date when data kiedy dnia",
    "balance": "balance saldo stan",
    "closing": "closing ending final końcowe końcowy końcu",
    "opening": "opening initial początkowe początkowy",
    "statement": "statement bank wyciąg wyciągu",
    "trade": "trade transaction transakcja transakcji",
    "settlement": "settlement settle settles value rozliczenie rozliczenia rozrachunku",
    "counterparty": "counterparty kontrahent kontrahentem",
    "beneficiary": "beneficiary recipient odbiorca odbiorcą",
    "rate": "rate exchange kurs wymiany",
    "buy": "buy bought purchased kupna kupiono kupna zakup",
    "sell": "sell sold sprzedano sprzedaży",
    "amount": "amount total kwota kwotę ile wartość",
    "payment": "payment paid booked zapłacono przelew zaksięgowano przelewu",
    "supplier": "supplier vendor dostawca wystawca",
    "confirmation": "confirmation potwierdzenie potwierdzeniu",
}


def norm(s):
    return (
        unicodedata.normalize("NFKD", s.lower().replace("ł", "l"))
        .encode("ascii", "ignore")
        .decode()
    )


LOOKUP = {norm(x): k for k, v in ALIASES.items() for x in v.split()}
STOP = {
    "the",
    "is",
    "are",
    "was",
    "what",
    "which",
    "how",
    "much",
    "did",
    "this",
    "that",
    "a",
    "an",
    "for",
    "of",
    "to",
    "on",
    "at",
    "in",
    "from",
    "i",
    "do",
    "za",
    "jaki",
    "jaka",
    "jakie",
    "jest",
    "byla",
    "byl",
    "bylo",
    "na",
    "w",
    "z",
    "sie",
    "kto",
    "czy",
    "ma",
    "dla",
    "po",
    "mi",
    "prosze",
    "podaj",
    "wynosi",
    "wynosilo",
}


def terms(text):
    return {
        LOOKUP.get(t, t)
        for t in re.findall(r"[a-z0-9]+(?:-[a-z0-9]+)*", norm(text))
        if t not in STOP
    }


def encode(text):
    vector = [0.0] * 1024
    for term in terms(text):
        index = (
            int.from_bytes(hashlib.sha256(term.encode()).digest()[:4], "little") % 1024
        )
        vector[index] += 2 if term in ALIASES or "-" in term else 1
    length = math.sqrt(sum(v * v for v in vector)) or 1
    return sqlite_vec.serialize_float32([v / length for v in vector])


def retrieve(db, query):
    tokens = terms(query)
    if {"amount", "invoice"} <= tokens:
        tokens.add("deadline")
    if "deadline" in tokens and "amount" not in tokens:
        tokens.add("date")
    if not tokens:
        return []
    results = []
    for row in db.execute(
        """SELECT p.id,p.doc,d.name,p.number,p.source,p.body,
        vec_distance_cosine(p.embedding,?) AS distance FROM pages p
        JOIN documents d ON d.id=p.doc ORDER BY distance,p.id""",
        (encode(query),),
    ):
        text = row["body"]
        matched = tokens & terms(text)
        if not matched or len(matched) / len(tokens) < 0.45:
            continue
        if any(
            "-" in t and any(c.isdigit() for c in t) and t not in matched
            for t in tokens
        ):
            continue
        lines = text.splitlines()
        lines.sort(
            key=lambda line: (len(terms(line) & tokens), bool(PATTERN.match(line))),
            reverse=True,
        )
        quote = next((x for x in lines if terms(x) & tokens), None)
        if quote:
            item = dict(row)
            item.pop("distance")
            item["quote"] = quote
            item["rank"] = (
                0.28 * bool(PATTERN.match(quote))
                + len(matched) / len(tokens)
                + (1 - (row["distance"] or 0)) * 0.4
                + len(tokens & terms(quote)) / len(tokens) * 0.4
            )
            results.append(item)
    return sorted(results, key=lambda x: -x["rank"])[:3]
