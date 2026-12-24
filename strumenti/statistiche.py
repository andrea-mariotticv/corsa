#!/usr/bin/env python3
"""Rigenera statistiche.json, i numeri della pagina Statistiche, dall'export di Salute.

Uso:
    python3 -I strumenti/statistiche.py "<export di Salute>.zip" statistiche.json

Lo zip e' quello che esce da Salute -> foto del profilo -> Esporta tutti i dati
sanitari. Viene letto senza estrarlo. Nel file in uscita finiscono solo pochi
numeri per ogni corsa: niente orari, posizioni, sonno o altri dati sanitari.
"""
import bisect
import json
import sys
import zipfile
import xml.etree.ElementTree as ET
from datetime import datetime

DAL = "2026-10-01"              # la prima corsa con l'orologio e' del 14 ottobre 2026
SOGLIE = (150, 166, 181, 195)   # dove cominciano Z2, Z3, Z4 e Z5 (FC massima 209)
TIENI = 15                      # un valore misurato vale finche' arriva il successivo, al massimo 15 s

# Il cuore alla stessa velocita': minuti dal 6° al 25°, in piano, tra 6,5 e 8 km/h,
# ciascuno riportato a 7,2 km/h. Piano = potenza/velocita' vicina a quella dei tratti
# piatti (circa 20 W per km/h); la correzione per la velocita' e' di 6 battiti per
# km/h. Contano solo i minuti preceduti da almeno cinque minuti di corsa: dopo un
# tratto di cammino il cuore e' ancora in salita e i battiti risultano piu' bassi del
# vero. Servono almeno quattro minuti cosi' perche' la corsa abbia un valore.
# Sono costanti fisse, cosi' i valori vecchi non cambiano a ogni nuovo export.
VEL_RIF, VEL_MIN, VEL_MAX = 7.2, 6.5, 8.0
MINUTI = range(5, 25)           # indici da 0: dal 6° al 25° minuto in movimento
PIANO = (19.0, 20.8)            # watt per km/h
PENDENZA = 6.0                  # battiti per km/h
SALTO = 0.6                     # km/h: un minuto che cambia ritmo piu' di cosi' non conta
CORSA = 6.2                     # km/h: sotto, quel minuto e' cammino
DI_FILA = 5                     # minuti di corsa che devono precedere un minuto valido
MIN_MINUTI = 4

# Tratti in cui l'orologio ha misurato male il battito (minuti in movimento, da-a).
# 14 ottobre: per 12 minuti ha agganciato la cadenza (145-150 a 9 km/h), poi dopo un
# buco di un minuto e' saltato a 198 a velocita' invariata.
FC_SCARTATA = {"2026-10-14": (0.0, 12.4)}

Q = "HKQuantityTypeIdentifier"
SERIE = ("HeartRate", "RunningSpeed", "RunningPower", "StepCount", "HeartRateRecoveryOneMinute")
SOLO_OROLOGIO = ("RunningSpeed", "RunningPower", "StepCount")


def quando(s):
    return datetime.strptime(s, "%Y-%m-%d %H:%M:%S %z").timestamp()


def leggi(percorso):
    """Una sola passata sullo zip: le corse e le serie che servono, dal DAL in poi."""
    z = zipfile.ZipFile(percorso)
    xml = [i for i in z.infolist()
           if i.filename.endswith(".xml") and i.filename.count("/") == 1 and "cda" not in i.filename]
    nome = max(xml, key=lambda i: i.file_size).filename
    serie = {k: [] for k in SERIE}
    corse, esportato, radice = [], None, None
    with z.open(nome) as f:
        for ev, el in ET.iterparse(f, events=("start", "end")):
            if ev == "start":
                if radice is None:
                    radice = el
                continue
            if el.tag == "Record":
                tipo = el.get("type", "")
                if tipo.startswith(Q):
                    k = tipo[len(Q):]
                    s = el.get("startDate", "")
                    if k in serie and s >= DAL and (k not in SOLO_OROLOGIO or "Watch" in el.get("sourceName", "")):
                        serie[k].append((quando(s), quando(el.get("endDate", s)), float(el.get("value", "nan"))))
                radice.clear()
            elif el.tag == "Workout":
                s = el.get("startDate", "")
                if el.get("workoutActivityType") == "HKWorkoutActivityTypeRunning" and s >= DAL:
                    km = None
                    for st in el.findall("WorkoutStatistics"):
                        if st.get("type") == Q + "DistanceWalkingRunning" and st.get("sum"):
                            km = float(st.get("sum")) * {"km": 1, "m": 0.001, "mi": 1.609344}.get(st.get("unit"), 1)
                    corse.append({
                        "inizio": quando(s), "fine": quando(el.get("endDate")), "giorno": s[:10],
                        "km": km, "app": el.get("sourceName", "").replace("\xa0", " "),
                        "eventi": sorted((e.get("type", "").replace("HKWorkoutEventType", ""), quando(e.get("date")))
                                         for e in el.findall("WorkoutEvent") if e.get("date")),
                    })
                radice.clear()
            elif el.tag == "ExportDate":
                esportato = el.get("value", "")[:10]
    for k in serie:
        serie[k].sort()
    return {"serie": serie, "corse": corse, "esportato": esportato}


def segmenti(c):
    """Tratti in movimento: dall'inizio alla prima pausa, da ogni ripresa alla pausa dopo.
    Nike Run Club chiude con una pausa senza ripresa: li' finisce la corsa."""
    tratti, da, in_moto = [], c["inizio"], True
    for tipo, t in sorted(c["eventi"], key=lambda e: e[1]):
        if tipo in ("Pause", "MotionPaused") and in_moto:
            tratti.append((da, t))
            in_moto = False
        elif tipo in ("Resume", "MotionResumed") and not in_moto:
            da, in_moto = t, True
    if in_moto:
        tratti.append((da, c["fine"]))
    return [(a, b) for a, b in tratti if b > a]


class Tenuta:
    """Valore al secondo s: l'ultimo misurato prima di s, se non e' piu' vecchio di TIENI."""
    def __init__(self, righe, a, b):
        dentro = [r for r in righe if a - TIENI <= r[0] <= b]
        self.t = [r[0] for r in dentro]
        self.v = [r[2] for r in dentro]

    def __call__(self, s):
        i = bisect.bisect_right(self.t, s) - 1
        return self.v[i] if i >= 0 and s - self.t[i] <= TIENI else None


def zona(fc):
    return sum(fc >= x for x in SOGLIE)


def calcola_corsa(c, serie, dettagli=False):
    tratti = segmenti(c)
    secondi = [s for a, b in tratti for s in range(int(a), int(b))]
    if not secondi:
        return None
    a, b = tratti[0][0], tratti[-1][1]
    fc_al = Tenuta(serie["HeartRate"], a, b)
    vel_al = Tenuta(serie["RunningSpeed"], a, b)
    pot_al = Tenuta(serie["RunningPower"], a, b)
    fc = [fc_al(s) for s in secondi]
    vel = [vel_al(s) for s in secondi]
    pot = [pot_al(s) for s in secondi]
    if c["giorno"] in FC_SCARTATA:
        da, a_min = FC_SCARTATA[c["giorno"]]
        for i in range(int(da * 60), min(len(fc), int(a_min * 60))):
            fc[i] = None

    misurati = [x for x in fc if x is not None]
    zone = [0] * 5
    for x in misurati:
        zone[zona(x)] += 1

    # cadenza: i passi dell'orologio, ripartiti in modo uniforme dentro ogni campione
    passi, dove = 0.0, set(secondi)
    for s0, s1, v in serie["StepCount"]:
        if s1 < a or s0 > b or s1 <= s0:
            continue
        dentro = sum(1 for s in range(int(s0), int(s1)) if s in dove)
        passi += v * dentro / (s1 - s0)

    # recupero: il valore che l'orologio registra dopo la corsa
    rec = [r[2] for r in serie["HeartRateRecoveryOneMinute"] if c["fine"] - 120 <= r[0] <= c["fine"] + 900]

    # il cuore alla stessa velocita'
    righe, prec, di_fila = [], None, 0
    for m in range(len(secondi) // 60):
        blocco = range(60 * m, 60 * m + 60)
        f = [fc[i] for i in blocco if fc[i] is not None]
        v = [vel[i] for i in blocco if vel[i] is not None]
        p = [pot[i] for i in blocco if pot[i] is not None]
        if min(len(f), len(v), len(p)) < 50:
            prec, di_fila = None, 0
            continue
        fm, vm, pm = sum(f) / len(f), sum(v) / len(v), sum(p) / len(p)
        riga = {"min": m + 1, "fc": fm, "vel": vm, "pot": pm, "rapp": pm / vm,
                "salto": None if prec is None else abs(vm - prec), "di_fila": di_fila}
        riga["vale"] = (m in MINUTI and VEL_MIN <= vm <= VEL_MAX and PIANO[0] <= pm / vm <= PIANO[1]
                        and riga["salto"] is not None and riga["salto"] <= SALTO and di_fila >= DI_FILA)
        righe.append(riga)
        prec = vm
        di_fila = di_fila + 1 if vm >= CORSA else 0
    validi = [r["fc"] - PENDENZA * (r["vel"] - VEL_RIF) for r in righe if r["vale"]]

    durata = len(secondi) / 60
    esito = {
        "data": c["giorno"],
        "km": round(c["km"], 2) if c["km"] else None,
        "min": round(durata, 2),
        "fc": round(sum(misurati) / len(misurati), 1) if misurati else None,
        "fcMax": round(max(misurati)) if misurati else None,
        "zone": [round(x / 60, 1) for x in zone],
        "fc72": round(sum(validi) / len(validi), 1) if len(validi) >= MIN_MINUTI else None,
        "fc72n": len(validi),
        "rec": round(rec[0], 1) if rec else None,
        "cad": round(passi / durata) if passi else None,
    }
    if dettagli:
        esito["righe"] = righe
    return esito


def calcola(dati, dettagli=False):
    corse = sorted(dati["corse"], key=lambda c: c["inizio"])
    tenute = []
    for c in corse:   # due app aperte sulla stessa corsa: resta quella con la distanza
        if tenute and c["inizio"] < tenute[-1]["fine"] - 60:
            if (c["km"] or 0) > (tenute[-1]["km"] or 0):
                tenute[-1] = c
            continue
        tenute.append(c)
    uscita = [calcola_corsa(c, dati["serie"], dettagli) for c in tenute]
    return {
        "aggiornato": dati["esportato"],
        "soglie": list(SOGLIE),
        "corse": [e for e in uscita if e and e["min"] >= 3],
    }


if __name__ == "__main__":
    if len(sys.argv) != 3:
        sys.exit(__doc__)
    stat = calcola(leggi(sys.argv[1]))
    with open(sys.argv[2], "w", encoding="utf-8") as f:
        json.dump(stat, f, ensure_ascii=False, separators=(",", ":"))
        f.write("\n")
    print(len(stat["corse"]), "corse, aggiornato al", stat["aggiornato"])
    for e in stat["corse"]:
        print(" ", e["data"], e["km"], "km", e["min"], "min | FC", e["fc"], e["fcMax"], "| zone", e["zone"],
              "| a 7,2:", e["fc72"], "(" + str(e["fc72n"]) + ")", "| rec", e["rec"], "| cad", e["cad"])
