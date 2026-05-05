# RL Bútor Konfigurátor PoC – Architektúra és Specifikáció

## 1. A Projekt Célja (PoC)
Ez a projekt egy Megerősítéses Tanuláson (Reinforcement Learning - RL) alapuló moduláris bútor-konfigurátor prototípusa[cite: 1]. 
A PoC legfőbb célja egy **adatvezérelt, modell-agnosztikus architektúra** felépítése. A rendszer bebizonyítja, hogy egy MI ágens képes pusztán metaadatok (csatlakozási szabályok) alapján, a 3D geometria hardcode-olása nélkül, stabil és funkcionális struktúrákat összeállítani[cite: 1].

## 2. Technológiai Stack és Architektúra
A rendszer szigorúan szétválasztja a vizuális szimulációt és a mesterséges intelligencia döntéshozatalát[cite: 1].

### Szimulációs Környezet (Frontend / Headless)
* **Keretrendszer:** TypeScript + Vite.
* **Renderelés és Fizika:** Babylon.js (v6+) és Havok Physics motor[cite: 1].
* **Tanítási Mód:** Node.js környezetben futó `NullEngine` (grafika nélküli, gyorsított futtatás szerveroldalon)[cite: 1].

### Mesterséges Intelligencia (Backend / AI)
* **Környezet:** Python 3.10+ (Apple Silicon MPS gyorsítással).
* **RL Keretrendszer:** Ray RLlib (PPO algoritmussal)[cite: 1].
* **Interfész:** Gymnasium (állapottér és cselekvési tér definiálására)[cite: 1].
* **Hálózat:** Gráf Neurális Hálózatok (GNN) az állapot-reprezentációhoz[cite: 1].

### Kommunikációs Híd
* **Protokoll:** WebSockets az alacsony késleltetésű, kétirányú kapcsolatért[cite: 1].
* **Adatcsere:** JSON-alapú RLlink protokoll (megfigyelések, akciómaszkok, jutalmak és lépések továbbítása)[cite: 1].

---

## 3. Adatvezérelt Absztrakció (A Katalógus Rendszer)
A 3D modellek és a csatlakozási szabályok szét vannak választva a kód logikájától, szimulálva egy jövőbeli adminisztrációs felületet.

* **Vizuális és Fizikai Réteg:** Egyszerű `.glb` / `.gltf` 3D CAD modellek, amelyek kizárólag a megjelenítésért és a térbeli kiterjedésért (bounding box) felelnek.
* **Logikai Réteg (Metaadat):** Egy `parts_catalog.json` fájl definiálja az alkatrészek paramétereit (tömeg, csatlakozási pontok térbeli koordinátái, socket típusok és kompatibilitási szabályok).
* **RL Ágens Nézőpontja:** Az MI nem lát 3D modelleket, kizárólag a JSON-ből generált matematikai gráfot és a kompatibilis csatlakozási pontokat értelmezi.

---

## 4. Racionális Szabályok és Peremfeltételek (A PoC Keretei)
A kombinatorikai robbanás elkerülése és a gyors betanulás érdekében a PoC szigorú, egyszerűsített szabályrendszerrel operál.

* **Alkatrészkészlet:** Szigorúan 2 típusú entitás: "Asztallap" és "Láb"[cite: 1].
* **Maximális Elemszám:** Epizódonként maximum 6 darab alkatrész (1 Asztallap + 5 Láb).
* **Csatlakozási Pontok (Sockets):**
  * Asztallap: 4 darab csatlakozási pont (alsó sík, négy sarok).
  * Láb: 1 darab csatlakozási pont (felső sík).
* **Inkompatibilitás:** Egy láb csatlakozója szigorúan csak asztallap csatlakozójával köthető össze (láb a lábhoz nem csatlakozhat).

---

## 5. Akciómaszkolás és Fizikai Validáció
* **Logikai Akciómaszkolás (Action Masking):** A rendszer determinisztikusan kizárja (maszkolja) azokat a lépéseket, ahol a kiválasztott csatlakozó már foglalt, vagy a szabályok szerint inkompatibilis[cite: 1].
* **Fizikai Ütközésvizsgálat (Collision):** A térbeli ütközéseket a Babylon.js Havok motorja detektálja[cite: 1]. Az ütközést okozó lépéseket az akciómaszkolás nem szűri ki előre (a teljesítmény megőrzése végett), hanem a rendszer azonnali **negatív jutalommal** (büntetéssel) és az epizód lezárásával tanítja meg az ágensnek a helyes térbeli elrendezést[cite: 1].

---

## 6. Tanítási Stratégia: Curriculum Learning
A tanulás egymásra épülő fázisokra bontva történik (Curriculum Learning)[cite: 1].

* **1. Fázis (Motoros Kontroll):** A siker kritériuma kizárólag 1 db Láb és 1 db Asztallap ütközésmentes, érvényes összekapcsolása[cite: 1].
* **2. Fázis (Stabilitás):** Stabil, felborulásmentes 4 lábú asztal összeszerelése a Havok fizikai szimuláció validálásával.
