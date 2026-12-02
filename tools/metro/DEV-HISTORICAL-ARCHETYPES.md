# Historical archetype producer (DEV, separate from existing baselines)

`export_dev_historical_archetypes.py #47.zip assignments.tsv RX RZ PARCEL`
regenerates a development envelope by original source parcel, not by an
architecture catalogue lookup. Use the actual native west or east TSV for
the respective signed region. The source archive, ledger, site, district,
street, terrain, capacity and authored epoch are bound. No calendar dates
are inferred for STRATA epochs. These variants do not replace the closed
AGC3/AGC4 west geometry, east cohort, HCP1 or original 004.

| Prototype | Historical input | Actual production rule |
|---|---|---|
| Early serial walk-up | [1955 decree](https://docs.historyrussia.org/ru/nodes/257933), [Rubanenko's 1959 Cheryomushki project report](https://eclipse.uacg.bg/catalog/view/GZ7NI248YW), [1960 1-464-1Т project album record](https://rusneb.ru/catalog/000200_000018_rc_4738689/), [II-Л.1-62 official text reproduction](https://meganorm.ru/Data2/1/4293800/4293800719.htm) | Common repeatable frontage bays, separate ground door, flat roof and ground-bearing piers. A short run of levels varies with real raw assignment and available area; actual cases 4 storeys. The historical album describes a specific 5-storey project, not this geometry and not a rule for every building. |
| Later sectional recessed volume | [МНИИТЭП's own archived project survey](https://www.mosarchinform.ru/archiv/p2_articleid/12184), [RSL official II-Л.1-71 edition](https://search.rsl.ru/ru/record/01007605423) | Later source epoch, sufficient assignment pressure, frontage and lot depth; recessed upper volume with asymmetric returns from actual ground differences. A repeated stair void and, when indicated by model height, a separate lift reserve remain through upper decks. This does not transplant a real series or a prescribed modular width. |
| Terrain pavilion | [Moscow heritage study quoting original design material for the Pioneers' Palace](https://www.mos.ru/upload/documents/files/6855/AKTGIKENPDKosigina172korpys.pdf#page=16), [official II-Л.2-72 printing](https://search.rsl.ru/ru/record/01008316369) | Public use and slope produce two supported room volumes at measured elevations, rather than imposing a platform or claiming two physically connected rooms. Original historic precedent illustrates terrain-responsive pavilion composition, not a copy or dictation of transit dimensions. |

The geometry emits openings, individual floor elevations and thicknesses,
oriented lot-frame polygons, dry exact bearing piers, and through-core
deck voids. Exact deck area (excluding holes) over authored lot area is
a geometry measure, not habitable area nor regulatory floor-area ratio.
An actual stair flight, lift, landing, direct-lit rooms, sanitary/wet
rooms, other exits and emergency/enclosure checks remain unproven. Section
references are edition-specific. No compliance check is marked PASS; exact
Soviet dimension minima are not inferred from an archive catalogue title.

`export_dev_historical_archetypes.py #47.zip east.tsv 0 0 phase` separately
opens the already exact two workshop phases (later demand plus supported
annex and clear original-to-new portal). It does not claim the archive
records a retrofit. The project author's 1976
[experimental Northern Chertanovo report](https://search.rsl.ru/ru/record/01007013639)
is a research lead, not evidence for invented interlinks, advanced systems
or calendar assumptions. Retrofuturism can be a later, separately selected
what-if policy evaluated against surveyed clearance and supports; no
retrofuture building is generated in this revision.

Regression: `python3 tools/metro/test_dev_historical_archetypes.py #47.zip west.tsv east.tsv`.
