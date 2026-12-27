# Corsa

Il piano di corsa delle otto settimane, giorno per giorno, da consultare dal telefono.

- **Oggi** — cosa fare oggi, e il resto della settimana.
- **Statistiche** — le corse dalla ripresa: minuti a settimana, zone,
  battiti alla stessa velocità, recupero e l'elenco di tutte le uscite.
- **Regole** — le sei regole e le zone di frequenza cardiaca.

Ogni allenamento si apre toccandolo: si alza una scheda con la spiegazione
di come va fatto. Il cerchio a destra lo segna come fatto; le spunte restano
sul telefono (`localStorage`), non vanno da nessuna parte.

Nei giorni di forza la scheda è un piano completo: riscaldamento, i tre
esercizi con serie e ripetizioni, un disegno di come si fanno, gli errori
da evitare e il link a un video su YouTube. Nei giorni di riposo c'è un
video di stretching, facoltativo. I disegni sono SVG dentro la pagina, i
video sono semplici link: nessun contenuto esterno viene caricato.

Pagina statica, nessuna dipendenza, nessun dato raccolto.
Funziona offline una volta aperta la prima volta.
Quando la riapri controlla se online c'è una versione più nuova, o se nel frattempo
è cambiato il giorno: in quel caso si ricarica da sola, restando sulla pagina dov'eri.

## Sul telefono

Aprila in Safari e scegli **Condividi → Aggiungi a Home**: si installa come app,
a tutto schermo e senza barra del browser.

## notifica.json

Mappa `data → cosa fare`, pensata per una scorciatoia iOS che la legge
ogni mattina e mostra la notifica. Esempio:

```json
{ "2026-12-15": "Facile in piano · 40′. FC sotto 165 · guarda l'orologio" }
```

## Il promemoria del mattino

GitHub Pages serve pagine statiche: non ha un server che possa mandare
notifiche da solo. Su iPhone la via affidabile e' una **automazione** di
Comandi, che legge `notifica.json` e mostra cosa c'e' da fare oggi.

App **Comandi** → scheda **Automazione** → **＋** → **Ora del giorno**
→ 07:30, **Giornaliera** → **Esegui immediatamente**.

Poi quattro azioni, in quest'ordine:

| # | Azione | Come impostarla |
|---|---|---|
| 1 | Ottieni contenuto di URL | `https://andrea-mariotticv.github.io/corsa/notifica.json` |
| 2 | Formatta data | Data: *Data corrente* · Formato personalizzato: `yyyy-MM-dd` |
| 3 | Ottieni valore dal dizionario | Chiave: *Data formattata* (passo 2) · in: *Contenuto dell'URL* (passo 1) |
| 4 | Mostra notifica | *Valore dal dizionario* (passo 3) |

Al mattino arriva una notifica tipo:

> Corsa continua · 40′. FC sotto 168 · guarda l'orologio

Nei giorni fuori dalle otto settimane il passo 3 non trova niente e la
notifica resta vuota: e' il comportamento atteso.

## statistiche.json

I numeri della pagina Statistiche. Li produce `strumenti/statistiche.py`
dall'export di Salute (Salute → foto del profilo → Esporta tutti i dati
sanitari), letto direttamente dallo zip:

```sh
python3 -I strumenti/statistiche.py "dati esportati.zip" statistiche.json
```

Per ogni corsa ci sono solo data, distanza, tempo in movimento, frequenza
media e massima, minuti per zona, battiti a 7,2 km/h in piano, recupero
dopo un minuto e cadenza: niente orari, posizioni o altri dati sanitari.
I grafici sono SVG disegnati nella pagina; ognuno ha anche la sua tabella
(pulsante **Numeri**).

## Pubblicare una modifica

A ogni pubblicazione si alza `VERSIONE` in fondo a `index.html` (`corsa-v9` →
`corsa-v10`). È il numero che l'app confronta quando la riapri per capire che deve
ricaricarsi, e dà il nome alla cache del service worker (`sw.js?v=...`).
