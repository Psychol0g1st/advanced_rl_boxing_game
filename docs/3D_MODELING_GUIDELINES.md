# 3D Modell Készítési és Exportálási Szabályzat (PoC)

Ez a dokumentum rögzíti azokat a szigorú szabályokat, amelyeket a 3D objektumok modellezése és exportálása során be kell tartani. A rendszerünk **tulajdonság-vezérelt (property-driven)**, **név-agnosztikus**, és az ipari robotikai szimulátorok automatizált csatlakozópont-felismerési (Socket Parsing) elveire épül.

## 1. Az Univerzális Origó (Pivot Point) Szabály (A "Szent Grál")

A legkritikusabb szabály a 3D modellezés során a modell lokális origójának `(X:0, Y:0, Z:0)` helyes meghatározása. 
**KIVÉTEL NÉLKÜL MINDEN alkatrész (lap, pillér, toldó, aszimmetrikus elem) origója szigorúan a geometria térbeli mértani közepén (Bounding Box Center / Center of Mass) kell, hogy legyen!**

* **Előnyök:** Ez biztosítja az alkatrészek univerzális forgathatóságát (a matematika torzításmentes marad fejjel lefelé fordítva is), és a Babylon.js Havok fizikai motorja eltolások (offsetek) nélkül, maximális sebességgel tudja számolni a súlypontot és az egyensúlyt[cite: 1].

## 2. Automatizált Csatlakozási Pontok (A "Blender Empty" Workflow)

A csatlakozási pontok (Sockets) térbeli koordinátáit **NEM** írjuk be manuálisan semmilyen kódba vagy JSON fájlba. A koordinátákat a szimulátor automatikusan olvassa ki a 3D modellből (`.glb` fájl).

### A Névkonvenció és Kialakítás:
A 3D modellben a csatlakozókat láthatatlan segédobjektumokkal (Blenderben: `Empty`) jelöljük ki. A Babylon.js ezeket `TransformNode`-ként fogja értelmezni.
A kompatibilitást egy szigorú "Apa-Anya" (Male/Female) típusrendszer határozza meg, amelyet a névnek tartalmaznia kell:

* **`SOCKET_MALE_[EGYEDI_NÉV]`** (Dugó, amely csak Female-be mehet)
* **`SOCKET_FEMALE_[EGYEDI_NÉV]`** (Fogadó, amely csak Male-t fogad)

### A Blender Munkafolyamat Lépésről Lépésre:
1. Készítsd el a 3D modellt, textúrázd, és állítsd az origóját a mértani közepére.
2. Hozz létre egy `Empty` objektumot (pl. *Plain Axes*).
3. Mozgasd az `Empty`-t pontosan arra a pontra, ahol a csatlakozást szeretnéd.
4. Nevezd át a fenti konvenció szerint (pl. `SOCKET_FEMALE_TOP_LEFT`).
5. **Kritikus lépés:** "Szülősítsd" (Parent) az `Empty`-t a fő 3D modellhez (`Ctrl + P` -> *Object*), hogy az a modell hierarchiájába kerüljön.
6. Ismételd ezt meg az összes kívánt csatlakozóval, majd exportáld a modellt.

## 3. Az Admin/JSON Réteg Szerepe

Mivel a `.glb` fájl tartalmazza a térbeli helyzetet (XYZ) és a típus-alapot (Male/Female), a jövőbeli adminisztrációs felület (és a jelenlegi `parts_catalog.json`) feladata drasztikusan leegyszerűsödik. 
A metaadatokban csak hivatkozunk a modellre, és extra fizikai/kinematikai tulajdonságokkal ruházhatjuk fel a már felismert socketeket (pl. hogy a jövőben egy adott csatlakozó merev kötés, forgó zsanér, vagy csúszó sín-e).

## 4. Alapvető Modellezési Szabályok

* **Mértékegység (Scale):** 1 egység a 3D szoftverben = 1 méter a Babylon.js-ben. Kérjük, valós méretben modellezz!
* **Transzformációk Véglegesítése (Apply / Freeze Transforms):** Exportálás előtt a modell Scale (méret) értéke szigorúan `(1, 1, 1)`, a Rotation (forgatás) értéke pedig `(0, 0, 0)` kell legyen! *(Blenderben: `Ctrl + A` -> Apply All Transforms)*.
* **Export Formátum:** Kizárólag `.glb` (GLTF Binary). Bekapcsolt beágyazott textúrákkal és geometriával.

## 5. Fizikai (Havok) Optimalizációs Szabály

A szimuláció gyorsasága és a stabilitás érdekében:
* **Low-Poly:** Minimalizáld a poligonszámot. A csatlakozási pontokhoz NE modellezz fizikai lyukakat vagy csapokat a hálóba (Mesh).
* **Egyszerű Colliderek:** Az alkatrészek befoglaló formája (bounding box) maradjon minél közelebb a matematikai primitívekhez (téglatest, henger), kerülve az extrém konkáv (homorú) formákat.

## 6. Koordináta-rendszer Eltérések Kezelése (Z-Up vs Y-Up)

* A Blender alapértelmezetten **Z-Up** (a Z tengely a magasság).
* A Babylon.js szimulátor **Y-Up** rendszert használ.

**Exportálási Szabály:** A `.glb` exportáló beállításaiban szigorúan be kell kapcsolni az **"+Y Up"** konverziót, hogy a kódban a magasság megfelelően az Y tengelyre kerüljön.
