# RL Bútor Konfigurátor PoC – Technikai Dokumentáció

## 1. Projekt Leírása és Célkitűzések

### Áttekintés
Ez a projekt egy **Megerősítéses Tanuláson (Reinforcement Learning - RL)** alapuló moduláris bútor-konfigurátor prototípusa (Proof of Concept). A rendszer célja, hogy egy mesterséges intelligencia ágens képes legyen önállóan vagy asszisztált módon funkcionális és fizikailag stabil bútorstruktúrákat (pl. asztalok, polcrendszerek) összeállítani véges számú alkatrészkészletből.

### Fő Célkitűzések
* **Intelligens Összeszerelés:** Olyan algoritmus fejlesztése, amely megérti az alkatrészek közötti kapcsolódási pontok (socketek) hierarchiáját.
* **Fizikai Validáció:** A Babylon.js fizikai motorjának (Havok) segítségével a stabilitás és az ütközések valós idejű ellenőrzése.
* **Skálázható Architektúra:** A szimulációs környezet (Babylon.js) és a tanítási logika (Ray RLlib) szétválasztása, lehetővé téve a lokális, nagy teljesítményű tanítást.

---

## 2. Technológiai Stack Specifikáció

A rendszer két fő pillérre épül, amelyek WebSocketen keresztül kommunikálnak egymással.

### 2.1. Kliens-oldal és Szimulációs Környezet (Frontend / Headless)
Ez a réteg felel a 3D-s világ megjelenítéséért és a fizikai szimuláció futtatásáért.

* **Nyelv:** TypeScript
* **3D Motor:** Babylon.js (v6+)
* **Fizikai Motor:** Havok Physics (ütemezés és ütközésvizsgálat)
* **Fejlesztői Eszközök:** Vite (gyors HMR és bundle folyamat)
* **Tanítási Mód (Headless):** Node.js környezetben futó `NullEngine`, amely grafikus kártya nélkül, szerveroldalon futtatja a Babylon.js logikát a tanítási ciklusok alatt.

### 2.2. RL Tanítási Réteg (Backend / AI)
Ez a réteg tartalmazza az ágens logikáját és a neurális hálózatokat.

* **Nyelv:** Python 3.10+ (Apple Silicon natív)
* **RL Keretrendszer:** Ray RLlib (PPO - Proximal Policy Optimization algoritmus használatával)
* **Környezeti Interfész:** Gymnasium (az Observation Space és Action Space definiálására)
* **Deep Learning Backend:** PyTorch (MPS - Metal Performance Shaders támogatással az M1 Max GPU kihasználásához)
* **Hálózati Architektúra:** Gráf Neurális Hálózatok (GNN / GAT) az alkatrészek topológiai kapcsolatainak elemzéséhez.

### 2.3. Kommunikációs Réteg (The Bridge)
A szimulátor és az ágens közötti adatcsere protokollja.

* **Protokoll:** WebSockets (kétirányú, alacsony latencia)
* **Üzenetformátum:** JSON-alapú RLlink (állapotok, jutalmak és akciómaszkok átadása)

---

## 3. Infrastruktúra és Tanítási Környezet

A projekt optimalizált futtatási környezete:
* **Operációs rendszer:** macOS (Sonoma vagy újabb)
* **Hardver:** Apple M1 Max (96 GB RAM)
* **Tanítási stratégia:** Lokális, párhuzamosított tanítás több "Rollout Worker" alkalmazásával, ahol a Node.js szimulátorok és a Python tanítási folyamat ugyanazon a gépen, memória-optimalizált módon fut.

---

## 4. Jövőbeli Kitekintés (Deployment)
A betanított modell exportálása **ONNX** formátumba történik, amely az **ONNX Runtime Web** segítségével közvetlenül a felhasználó böngészőjében fog futni, biztosítva a valós idejű, szerveroldali hívásmentes asszisztenciát.

## 5. Dokumenálás
Minden további információ és dokumentáció a /docs mappában található ebben a repóban. Fontos, hogy ha AI ágens vagy a fejlesztő módosít a projektben valamit, akkor egyrészt ellenőrízni, hogy megfelel a leírt szabályoknak vagy ha muszáj módosítani akkor át kell nézni a releváns dokumentáció fájlokat és frissíteni azokat is.
