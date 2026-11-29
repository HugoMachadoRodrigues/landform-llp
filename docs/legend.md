# Landform legend

Sixteen modelled groups, plus OTHER (unmatched and anthropogenic terms) and UNK (no landform term), which are not
modelled. Area shares are percentages of total CONUS SSURGO component area (map-unit acres × `comppct_r`),
UNK included, under the three legend versions (see [method.md](method.md#1-labels-from-soil-components-to-map-unit-composition)).
`Code` is the value of the group in the released map (0 = no data or water).

| Code | Group | Colour | Description | Terms | v1 (%) | v2 (%) | v3 (%) |
|---:|---|---|---|---:|---:|---:|---:|
| 14 | `UPL` | ![UPL](img/swatch/UPL.png) | Erosional uplands: hills, ridges, hillslopes | 19 | 30.38 | 27.38 | 26.62 |
| – | `UNK` |  | No landform described | 0 | 10.70 | 10.70 | 10.70 |
| 10 | `MTN` | ![MTN](img/swatch/MTN.png) | Mountains | 14 | 9.11 | 10.05 | 10.11 |
| 6 | `GL_TILL` | ![GL_TILL](img/swatch/GL_TILL.png) | Glacial: till and moraines | 15 | 7.13 | 9.01 | 8.94 |
| 3 | `FLU_FP` | ![FLU_FP](img/swatch/FLU_FP.png) | Fluvial: floodplains, channels and drainageways | 35 | 8.63 | 8.74 | 8.92 |
| 11 | `PIED` | ![PIED](img/swatch/PIED.png) | Piedmont: alluvial fans and pediments | 20 | 6.83 | 6.86 | 6.88 |
| 4 | `FLU_TR` | ![FLU_TR](img/swatch/FLU_TR.png) | Fluvial: stream terraces | 5 | 5.61 | 5.64 | 5.47 |
| 13 | `TAB` | ![TAB](img/swatch/TAB.png) | Tablelands, structural forms and scarps | 27 | 3.26 | 4.80 | 4.99 |
| 16 | `WET` | ![WET](img/swatch/WET.png) | Depressions and wetlands | 18 | 3.42 | 3.42 | 3.97 |
| 1 | `COAST` | ![COAST](img/swatch/COAST.png) | Coastal and marine | 48 | 2.77 | 3.62 | 3.64 |
| 2 | `EOL` | ![EOL](img/swatch/EOL.png) | Eolian: dunes, sand sheets, loess | 21 | 2.78 | 2.88 | 3.09 |
| 8 | `LAC` | ![LAC](img/swatch/LAC.png) | Lacustrine and playa | 26 | 2.06 | 2.51 | 2.46 |
| 5 | `GL_FLU` | ![GL_FLU](img/swatch/GL_FLU.png) | Glaciofluvial: outwash and ice-contact | 18 | 1.57 | 2.02 | 1.98 |
| 12 | `PLAIN` | ![PLAIN](img/swatch/PLAIN.png) | Plains and flats (undifferentiated) | 3 | 4.90 | 1.43 | 1.28 |
| 15 | `VOLC` | ![VOLC](img/swatch/VOLC.png) | Volcanic | 25 | 0.54 | 0.62 | 0.59 |
| 9 | `MASS` | ![MASS](img/swatch/MASS.png) | Mass movement | 21 | 0.18 | 0.18 | 0.19 |
| – | `OTHER` |  | Unmatched terms and anthropogenic forms | 76 | 0.09 | 0.09 | 0.10 |
| 7 | `KARST` | ![KARST](img/swatch/KARST.png) | Karst | 3 | 0.02 | 0.06 | 0.06 |

## Ordered rules

Exact-term overrides are checked first, then the keyword rules in this order; the first match wins.

| # | Keyword pattern (regular expression) | Group |
|---:|---|---|
| 1 | `anthrop\|mine\|spoil\|levee \(artificial\)\|dredge\|landfill\|urban` | ANTH |
| 2 | `sinkhole\|karst\|doline\|uvala` | KARST |
| 3 | `landslide\|slump\|earthflow\|rockfall\|debris` | MASS |
| 4 | `lava\|volcan\|cinder\|ash flow\|pyroclast\|tephra\|maar\|caldera` | VOLC |
| 5 | `dune\|interdune\|sand sheet\|blowout\|loess\|sand ramp` | EOL |
| 6 | `marine\|beach\|barrier\|tidal\|lagoon\|mangrove\|strand\|nearshore\|wave-cut\|wave-built\|marsh\|swale` | COAST if a coastal keyword is present, else WET |
| 7 | `outwash\|esker\|kame\|ice-\|glacial drainage\|crevasse\|glaciofluvial` | GL_FLU |
| 8 | `moraine\|drumlin\|till\|glacial` | GL_TILL |
| 9 | `playa\|lake\|lacustrine\|lakebed` | LAC |
| 10 | `fan\|pediment\|bajada\|piedmont\|alluvial cone` | PIED |
| 11 | `terrace` | FLU_TR |
| 12 | `flood\|levee\|backswamp\|meander\|channel\|alluvial flat\|oxbow\|slough\|scroll` | FLU_FP |
| 13 | `depression\|bog\|fen\|swamp\|pothole\|wetland\|basin` | WET |
| 14 | `mountain\|peak\|ridge crest\|cirque\|horn\|col$` | MTN |
| 15 | `plateau\|mesa\|butte\|cuesta\|hogback\|dip slope\|structural\|escarpment\|scarp\|cliff\|rim\|homoclinal\|canyon` | TAB |
| 16 | `hill\|ridge\|interfluve\|rise\|knoll\|knob\|slope\|side\|divide\|upland` | UPL |

<details><summary>91 exact-term overrides</summary>

| Term | Group |
|---|---|
| arroyos | FLU_FP |
| avalanche chutes | MTN |
| ballenas | PIED |
| bars | FLU_FP |
| basin floors | LAC |
| basin-floor remnants | LAC |
| bays (geom.) | COAST |
| benches | TAB |
| bluffs | TAB |
| bolsons | PIED |
| breaks | TAB |
| broad interstream divides | UPL |
| canyon walls | TAB |
| canyons | FLU_FP |
| carolina bays | WET |
| cirque floors | MTN |
| cirque headwalls | MTN |
| cirques | MTN |
| coastal plains | COAST |
| colluvial aprons | MASS |
| coulees | FLU_FP |
| coves | FLU_FP |
| deflation flats | EOL |
| delta plains | COAST |
| deltas | COAST |
| divides | UPL |
| drainageways | FLU_FP |
| draws | FLU_FP |
| erosion remnants | TAB |
| fan terraces | PIED |
| flats | PLAIN |
| flatwoods | COAST |
| flows | VOLC |
| fluviomarine terraces | COAST |
| free faces | TAB |
| glacial lakes | LAC |
| glacial lakes (relict) | LAC |
| glacial-valley floors | GL_FLU |
| glacial-valley walls | MTN |
| gorges | FLU_FP |
| gullies | FLU_FP |
| hummocks | UPL |
| interfluves | UPL |
| intermittent streams | FLU_FP |
| islands | COAST |
| kame moraines | GL_FLU |
| karstic marine terraces | COAST |
| kettles | GL_FLU |
| lahars | VOLC |
| lakes | LAC |
| ledges | TAB |
| loess bluffs | EOL |
| loess hills | EOL |
| meander belts | FLU_FP |
| mountain valleys | MTN |
| mud flats | COAST |
| mudflows | MASS |
| outwash deltas | GL_FLU |
| oxbows | FLU_FP |
| parna dunes | EOL |
| patterned ground | PLAIN |
| plains | PLAIN |
| playa dunes | EOL |
| pocosins | WET |
| point bars | FLU_FP |
| ravines | FLU_FP |
| rims | TAB |
| river valleys | FLU_FP |
| rivers | FLU_FP |
| rotational slides | MASS |
| saddles | UPL |
| salt marshes | COAST |
| seeps | WET |
| shores | COAST |
| slides | MASS |
| sloughs | FLU_FP |
| spits | COAST |
| spurs | UPL |
| strath terraces | FLU_TR |
| streams | FLU_FP |
| talus slopes | MASS |
| till-floored lake plains | LAC |
| toes | MASS |
| valley flats | FLU_FP |
| valley floors | FLU_FP |
| valley sides | UPL |
| valley trains | GL_FLU |
| valleys | FLU_FP |
| washes | FLU_FP |
| water-lain moraines | GL_TILL |
| wave-worked till plains | GL_TILL |

</details>

<details><summary>47 genetic landscape terms (v2 and v3)</summary>

| Landscape term | Group |
|---|---|
| alluvial plain remnants | FLU_TR |
| alluvial plains | FLU_FP |
| bajadas | PIED |
| barrier islands | COAST |
| basin floors | LAC |
| bays | COAST |
| bolsons | PIED |
| breaks | TAB |
| calderas | VOLC |
| canyonlands | TAB |
| coastal plains | COAST |
| delta plains | COAST |
| drumlin fields | GL_TILL |
| dune fields | EOL |
| estuaries | COAST |
| fan piedmonts | PIED |
| fault-block mountains | MTN |
| fluviomarine terraces | COAST |
| gulfs | COAST |
| ice-margin complexes | GL_TILL |
| karst | KARST |
| karstlands | KARST |
| lagoons | COAST |
| lake plains | LAC |
| lava fields | VOLC |
| lava plains | VOLC |
| lava plateaus | VOLC |
| marine terraces | COAST |
| meander belts | FLU_FP |
| mountain ranges | MTN |
| mountain systems | MTN |
| mountains | MTN |
| mountains or deeply dissected plateaus | MTN |
| outwash plains | GL_FLU |
| piedmont slopes | PIED |
| plateaus | TAB |
| plateaus or tablelands | TAB |
| sand plains | EOL |
| sandhills | EOL |
| semi-bolsons | PIED |
| shield volcanoes | VOLC |
| shore complexes | COAST |
| sinkhole karst | KARST |
| sounds | COAST |
| tablelands | TAB |
| till plains | GL_TILL |
| volcanic fields | VOLC |

</details>

## All 394 landform terms

Number of components and CONUS acres using each term as a representative landform.

<details><summary><b>UPL</b> — 19 terms</summary>

| Term | Components | Acres |
|---|---:|---:|
| hillslopes | 101,066 | 219,603,212 |
| hills | 85,139 | 170,990,307 |
| ridges | 58,524 | 137,729,663 |
| interfluves | 22,118 | 74,865,163 |
| rises | 13,723 | 14,513,907 |
| low hills | 4,049 | 8,487,442 |
| valley sides | 3,640 | 6,980,803 |
| knolls | 6,613 | 5,875,688 |
| hillsides | 5,430 | 4,581,149 |
| broad interstream divides | 1,186 | 3,421,740 |
| divides | 1,603 | 2,836,714 |
| upland slopes | 360 | 1,018,156 |
| high hills | 281 | 850,208 |
| knobs | 366 | 754,374 |
| hummocks | 154 | 240,276 |
| spurs | 90 | 149,696 |
| saddles | 172 | 112,385 |
| scree slopes | 44 | 66,259 |
| low sand ridges | 10 | 11,457 |

</details>

<details><summary><b>FLU_FP</b> — 35 terms</summary>

| Term | Components | Acres |
|---|---:|---:|
| flood plains | 81,626 | 103,635,877 |
| drainageways | 34,415 | 27,273,411 |
| flood-plain steps | 10,118 | 9,899,030 |
| natural levees | 3,179 | 7,882,159 |
| alluvial flats | 3,642 | 7,570,661 |
| backswamps | 2,134 | 7,313,050 |
| canyons | 2,500 | 4,239,103 |
| valleys | 1,777 | 4,026,300 |
| valley floors | 2,488 | 3,322,478 |
| draws | 1,662 | 2,930,197 |
| river valleys | 1,249 | 1,646,676 |
| channels | 1,810 | 1,411,727 |
| meander scrolls | 386 | 1,158,941 |
| valley flats | 536 | 1,105,288 |
| coves | 1,287 | 1,081,682 |
| bars | 310 | 652,236 |
| oxbows | 669 | 385,396 |
| streams | 222 | 291,853 |
| meander scars | 287 | 262,368 |
| gorges | 45 | 241,638 |
| sloughs | 426 | 232,868 |
| point bars | 156 | 191,465 |
| meandering channels | 135 | 158,062 |
| arroyos | 38 | 147,875 |
| intermittent streams | 52 | 147,419 |
| rivers | 96 | 140,175 |
| overflow stream channels | 194 | 102,060 |
| gullies | 32 | 101,819 |
| meanders | 62 | 94,720 |
| flood-plain splays | 121 | 92,210 |
| levees | 142 | 91,014 |
| washes | 131 | 74,787 |
| coulees | 20 | 32,134 |
| ravines | 89 | 31,359 |
| abandoned channels | 53 | 25,636 |

</details>

<details><summary><b>MTN</b> — 14 terms</summary>

| Term | Components | Acres |
|---|---:|---:|
| mountain slopes | 66,856 | 102,969,982 |
| mountains | 39,293 | 72,048,846 |
| mountainsides | 2,463 | 5,897,965 |
| hillsides or mountainsides | 2,895 | 4,675,606 |
| glacial-valley walls | 1,177 | 3,036,418 |
| mountain valleys | 2,444 | 1,513,075 |
| cirque headwalls | 380 | 1,329,080 |
| cirques | 413 | 916,992 |
| cirque floors | 332 | 531,139 |
| peaks | 683 | 460,616 |
| avalanche chutes | 146 | 192,069 |
| cirque platforms | 52 | 99,435 |
| horns | 1 | 39,139 |
| cirque walls | 16 | 22,757 |

</details>

<details><summary><b>GL_TILL</b> — 15 terms</summary>

| Term | Components | Acres |
|---|---:|---:|
| ground moraines | 33,308 | 64,445,874 |
| moraines | 28,178 | 38,608,636 |
| till plains | 21,751 | 31,852,816 |
| drumlins | 2,939 | 4,973,854 |
| drumlinoid ridges | 1,933 | 4,347,934 |
| end moraines | 2,422 | 3,169,019 |
| wave-worked till plains | 668 | 2,345,143 |
| lateral moraines | 573 | 1,230,132 |
| disintegration moraines | 1,182 | 1,198,206 |
| interdrumlins | 493 | 999,647 |
| recessionial moraines | 346 | 632,953 |
| water-lain moraines | 241 | 510,817 |
| terminal moraines | 202 | 165,379 |
| proglacial lakes (relict) | 32 | 30,551 |
| medial moraines | 5 | 3,539 |

</details>

<details><summary><b>PLAIN</b> — 3 terms</summary>

| Term | Components | Acres |
|---|---:|---:|
| plains | 15,508 | 60,381,947 |
| flats | 32,765 | 46,911,393 |
| patterned ground | 81 | 271,367 |

</details>

<details><summary><b>FLU_TR</b> — 5 terms</summary>

| Term | Components | Acres |
|---|---:|---:|
| stream terraces | 46,571 | 57,118,327 |
| terraces | 32,780 | 48,403,727 |
| paleoterraces | 7,684 | 16,388,233 |
| strath terraces | 1,287 | 1,165,941 |
| fluvial terraces | 145 | 100,996 |

</details>

<details><summary><b>WET</b> — 18 terms</summary>

| Term | Components | Acres |
|---|---:|---:|
| depressions | 69,551 | 56,825,914 |
| swales | 15,085 | 11,500,039 |
| marshes | 2,916 | 6,557,227 |
| swamps | 2,493 | 4,027,329 |
| bogs | 1,242 | 2,005,634 |
| closed depressions | 1,308 | 987,793 |
| pocosins | 122 | 912,081 |
| potholes | 1,058 | 604,923 |
| raised bogs | 61 | 418,582 |
| Carolina Bays | 93 | 414,048 |
| fens | 505 | 374,143 |
| open depressions | 168 | 237,213 |
| seeps | 404 | 205,131 |
| intermontane basins | 46 | 110,964 |
| deflation basins | 72 | 53,219 |
| geyser basins | 8 | 20,622 |
| semi-open depressions | 8 | 8,754 |
| swamps or marshes | 5 | 2,317 |

</details>

<details><summary><b>PIED</b> — 20 terms</summary>

| Term | Components | Acres |
|---|---:|---:|
| alluvial fans | 28,387 | 49,127,319 |
| fan remnants | 20,401 | 44,261,113 |
| fan terraces | 1,585 | 11,589,821 |
| pediments | 4,799 | 8,566,646 |
| fans | 4,082 | 7,692,400 |
| inset fans | 3,911 | 7,042,606 |
| fan piedmonts | 909 | 5,857,088 |
| fan aprons | 1,344 | 3,987,861 |
| fan skirts | 1,877 | 3,440,250 |
| rock pediments | 532 | 2,158,373 |
| eroded fan remnants | 1,850 | 2,126,836 |
| eroded fan remnant sideslopes | 1,096 | 1,054,685 |
| ballenas | 124 | 252,690 |
| alluvial cones | 116 | 172,258 |
| bajadas | 23 | 84,102 |
| washover-fan flats | 62 | 22,922 |
| fan collars | 31 | 21,625 |
| washover fans | 45 | 12,537 |
| washover-fan slopes | 36 | 10,491 |
| fanhead trenches | 10 | 7,018 |

</details>

<details><summary><b>COAST</b> — 48 terms</summary>

| Term | Components | Acres |
|---|---:|---:|
| marine terraces | 23,524 | 48,652,621 |
| flatwoods | 2,745 | 8,802,669 |
| fluviomarine terraces | 1,776 | 3,293,822 |
| coastal plains | 1,104 | 2,862,460 |
| deltas | 2,564 | 2,453,782 |
| tidal marshes | 1,360 | 2,055,429 |
| lagoons | 153 | 1,281,659 |
| beach ridges | 1,463 | 917,260 |
| delta plains | 95 | 688,145 |
| barrier beaches | 446 | 598,621 |
| beaches | 1,365 | 536,923 |
| beach terraces | 458 | 508,225 |
| nearshore zones (relict) | 267 | 374,799 |
| islands | 326 | 355,115 |
| beach plains | 305 | 289,226 |
| salt marshes | 244 | 263,068 |
| tidal flats | 213 | 259,434 |
| mangrove swamps | 171 | 254,835 |
| wind-tidal flats | 74 | 253,202 |
| karstic marine terraces | 193 | 238,233 |
| lagoon bottoms | 210 | 200,451 |
| barrier flats | 154 | 165,984 |
| strand plains | 92 | 163,683 |
| bays (geom.) | 11 | 145,145 |
| submerged upland tidal marshes | 68 | 98,614 |
| flood-tidal delta flats | 100 | 65,929 |
| spits | 76 | 64,277 |
| shores | 153 | 61,021 |
| estuarine tidal streams | 170 | 43,229 |
| back-barrier beaches | 148 | 41,459 |
| flood-tidal deltas | 34 | 40,360 |
| submerged wave-cut platforms | 65 | 38,750 |
| barrier coves | 56 | 37,311 |
| wave-cut platforms | 33 | 34,821 |
| barrier islands | 40 | 34,166 |
| mud flats | 4 | 27,595 |
| back-barrier flats | 116 | 24,495 |
| tidal inlets | 2 | 9,408 |
| submerged wave-built terraces | 27 | 7,726 |
| flood-tidal delta slopes | 54 | 5,149 |
| submerged mainland beaches | 36 | 3,014 |
| fringe-tidal marshes | 5 | 2,059 |
| submerged back-barrier beaches | 1 | 843 |
| terraces--outwash or marine | 20 | 804 |
| fluviomarine bottoms | 8 | 524 |
| barrier beaches (relict) | 1 | 288 |
| raised beaches | 5 | 240 |
| lagoon channels | 4 | 23 |

</details>

<details><summary><b>EOL</b> — 21 terms</summary>

| Term | Components | Acres |
|---|---:|---:|
| dunes | 8,329 | 28,118,142 |
| sand sheets | 4,811 | 14,544,543 |
| loess hills | 3,955 | 8,781,433 |
| interdunes | 4,725 | 7,025,986 |
| dune fields | 726 | 1,984,454 |
| loess bluffs | 199 | 552,687 |
| blowouts | 249 | 430,038 |
| shrub-coppice dunes | 39 | 379,385 |
| parna dunes | 77 | 159,192 |
| playa dunes | 71 | 141,817 |
| deflation flats | 8 | 108,842 |
| foredunes | 48 | 103,164 |
| dune slacks | 108 | 86,867 |
| climbing dunes | 7 | 34,508 |
| longitudinal dunes | 4 | 32,616 |
| sand ramps | 31 | 29,074 |
| parabolic dunes | 2 | 9,133 |
| falling dunes | 1 | 8,418 |
| barchan dunes | 2 | 1,127 |
| transverse dunes | 4 | 855 |
| dune lakes | 1 | 73 |

</details>

<details><summary><b>GL_FLU</b> — 18 terms</summary>

| Term | Components | Acres |
|---|---:|---:|
| outwash plains | 26,176 | 25,620,270 |
| outwash terraces | 6,435 | 4,809,272 |
| valley trains | 2,002 | 1,136,451 |
| outwash fans | 1,007 | 1,087,080 |
| glacial-valley floors | 484 | 974,376 |
| eskers | 1,514 | 954,896 |
| kame terraces | 808 | 948,586 |
| kames | 1,151 | 939,859 |
| pitted outwash plains | 519 | 505,267 |
| outwash deltas | 688 | 436,840 |
| glacial drainage channels | 852 | 394,362 |
| collapsed ice-walled lakebeds | 380 | 241,842 |
| kame moraines | 309 | 176,124 |
| kettles | 190 | 165,419 |
| ice-contact slopes | 114 | 64,471 |
| heads-of-outwash | 8 | 41,961 |
| collapsed outwash plains | 15 | 6,905 |
| crevasse fillings | 3 | 1,437 |

</details>

<details><summary><b>TAB</b> — 27 terms</summary>

| Term | Components | Acres |
|---|---:|---:|
| plateaus | 11,478 | 24,436,296 |
| escarpments | 8,529 | 12,919,019 |
| structural benches | 4,513 | 11,449,137 |
| mesas | 1,619 | 10,672,287 |
| benches | 1,906 | 4,046,205 |
| cuestas | 662 | 3,385,691 |
| scarps | 722 | 2,415,512 |
| dip slopes | 1,739 | 2,288,638 |
| ledges | 597 | 2,235,114 |
| breaks | 378 | 2,096,563 |
| cliffs | 675 | 1,981,310 |
| rims | 2,475 | 1,804,489 |
| erosion remnants | 767 | 1,450,833 |
| scarp slopes | 772 | 1,326,286 |
| canyon walls | 474 | 914,553 |
| hogbacks | 516 | 659,109 |
| buttes | 138 | 331,689 |
| homoclinal ridges | 181 | 321,819 |
| free faces | 112 | 234,496 |
| bluffs | 182 | 182,580 |
| canyon benches | 25 | 35,551 |
| fault-line scarps | 7 | 33,068 |
| cuesta valleys | 26 | 15,750 |
| cuestas or hogbacks | 5 | 9,760 |
| sea cliffs | 9 | 5,298 |
| main scarps | 6 | 1,460 |
| slot canyons | 1 | 275 |

</details>

<details><summary><b>LAC</b> — 26 terms</summary>

| Term | Components | Acres |
|---|---:|---:|
| lake plains | 17,165 | 16,628,576 |
| lake terraces | 4,430 | 7,565,626 |
| basin floors | 2,900 | 6,013,995 |
| playas | 2,479 | 4,282,496 |
| playa slopes | 1,210 | 3,659,643 |
| till-floored lake plains | 2,457 | 3,226,689 |
| lakes | 119 | 1,355,167 |
| lakebeds (relict) | 1,081 | 1,290,007 |
| lakebeds | 660 | 952,974 |
| basin-floor remnants | 377 | 847,873 |
| playa steps | 415 | 676,975 |
| playa rims | 79 | 530,118 |
| playa floors | 358 | 420,139 |
| glacial lakes (relict) | 715 | 386,419 |
| reworked lake plains | 372 | 224,885 |
| glacial lakes | 209 | 204,058 |
| relict lakebeds | 27 | 86,611 |
| lakeshores | 166 | 68,939 |
| playa lakes | 5 | 44,278 |
| flood-plain playas | 51 | 26,458 |
| collapsed lake plains | 22 | 12,373 |
| terraces--stream or lake | 8 | 9,921 |
| ephemeral oxbow lakes | 8 | 4,467 |
| pluvial lakes (relict) | 5 | 3,958 |
| oxbow lakes | 7 | 1,564 |
| pothole lakes | 4 | 225 |

</details>

<details><summary><b>VOLC</b> — 25 terms</summary>

| Term | Components | Acres |
|---|---:|---:|
| lava flows | 1,549 | 2,628,849 |
| volcanic fields | 407 | 2,439,655 |
| lava plateaus | 1,078 | 2,408,041 |
| lava plains | 509 | 1,683,602 |
| lava fields | 56 | 335,615 |
| volcanic cones | 162 | 281,812 |
| cinder cones | 293 | 272,076 |
| ash flows | 208 | 240,107 |
| flows | 91 | 212,914 |
| pyroclastic flows | 75 | 177,609 |
| calderas | 36 | 139,462 |
| aa lava flows | 17 | 124,298 |
| stratovolcanoes | 97 | 110,183 |
| lahars | 103 | 108,548 |
| volcanoes | 52 | 37,439 |
| volcanic pressure ridges | 12 | 31,402 |
| lava domes | 23 | 29,103 |
| shield volcanoes | 28 | 12,974 |
| volcanic domes | 45 | 11,255 |
| pahoehoe lava flows | 3 | 7,425 |
| volcanic necks | 4 | 6,711 |
| volcanic craters | 3 | 2,112 |
| maars | 3 | 1,687 |
| pyroclastic surges | 1 | 622 |
| lava trenches | 1 | 402 |

</details>

<details><summary><b>MASS</b> — 21 terms</summary>

| Term | Components | Acres |
|---|---:|---:|
| landslides | 1,468 | 1,672,077 |
| colluvial aprons | 469 | 746,273 |
| complex landslides | 670 | 581,890 |
| talus slopes | 321 | 513,671 |
| toes | 354 | 177,803 |
| slumps | 97 | 141,295 |
| earthflows | 294 | 120,288 |
| slump blocks | 50 | 90,846 |
| rockfalls | 176 | 85,097 |
| rotational slides | 42 | 82,963 |
| mudflows | 40 | 60,297 |
| debris flows | 79 | 36,502 |
| slides | 41 | 22,096 |
| debris avalanches | 15 | 16,508 |
| rockfall avalanches | 4 | 7,654 |
| debris falls | 3 | 6,666 |
| debris slides | 9 | 5,029 |
| rotational landslides | 2 | 2,518 |
| avalanche debris | 1 | 1,058 |
| debris spreads | 1 | 965 |
| rotational debris slides | 4 | 249 |

</details>

<details><summary><b>KARST</b> — 3 terms</summary>

| Term | Components | Acres |
|---|---:|---:|
| sinkholes | 757 | 509,101 |
| karst valleys | 55 | 31,686 |
| collapse sinkholes | 1 | 8,151 |

</details>

<details><summary><b>OTHER</b> — 76 terms</summary>

| Term | Components | Acres |
|---|---:|---:|
| troughs | 185 | 440,700 |
| pahas | 374 | 140,237 |
| slackwater areas | 34 | 125,984 |
| longshore bars (relict) | 105 | 123,473 |
| strike valleys | 172 | 99,530 |
| partial ballenas | 88 | 98,830 |
| monoclines | 42 | 98,125 |
| U-shaped valleys | 11 | 97,690 |
| drainhead complexes | 81 | 90,738 |
| mainland coves | 222 | 84,671 |
| valley-border surfaces | 74 | 69,271 |
| valley-floor remnants | 9 | 49,210 |
| perenial streams | 26 | 46,850 |
| dikes | 121 | 45,960 |
| domes | 21 | 45,821 |
| talus cones | 4 | 44,358 |
| headwalls | 59 | 42,161 |
| bay bottoms | 193 | 39,204 |
| reefs | 98 | 34,639 |
| ephemeral streams | 45 | 33,193 |
| plug domes | 25 | 32,148 |
| sag ponds | 20 | 31,052 |
| sags | 79 | 25,580 |
| inselbergs | 13 | 25,350 |
| distributaries | 9 | 24,767 |
| avalanche tracks | 4 | 22,796 |
| solifluction lobes | 5 | 22,206 |
| ash fields | 11 | 21,678 |
| roches moutonnees | 10 | 20,965 |
| headlands | 22 | 20,186 |
| anticlines | 40 | 18,934 |
| alpine glaciers | 5 | 17,974 |
| glaciers | 22 | 16,393 |
| gulches | 28 | 15,847 |
| shoals | 70 | 12,966 |
| sand flows | 1 | 12,844 |
| aretes | 7 | 12,343 |
| shore complexes | 51 | 11,406 |
| mima mounds | 15 | 10,663 |
| berms | 15 | 10,605 |
| monadnocks | 46 | 10,390 |
| V-shaped valleys | 8 | 9,715 |
| coppice mounds | 2 | 8,402 |
| coves (water) | 173 | 8,396 |
| salt ponds | 1 | 7,683 |
| grabens | 6 | 7,599 |
| block streams | 1 | 7,571 |
| giant ripples | 14 | 7,485 |
| creeps | 3 | 7,039 |
| shorelines | 10 | 5,851 |
| steptoes | 16 | 4,302 |
| meteorite craters | 12 | 4,144 |
| kipukas | 3 | 4,132 |
| estuaries | 3 | 3,442 |
| interior valleys | 5 | 3,107 |
| sills | 7 | 2,410 |
| rock glaciers | 2 | 1,787 |
| fosse | 2 | 1,716 |
| braided streams | 16 | 1,692 |
| backshores | 10 | 1,547 |
| notches | 1 | 1,286 |
| nunataks | 5 | 1,066 |
| tarns | 4 | 927 |
| rotational earth slides | 2 | 910 |
| hanging valleys | 4 | 867 |
| shoals (relict) | 15 | 660 |
| earth spreads | 2 | 657 |
| rock spreads | 1 | 650 |
| gaps | 14 | 452 |
| fault zones | 1 | 429 |
| hot springs | 2 | 373 |
| tors | 3 | 200 |
| fissure vents | 1 | 163 |
| translational earth slides | 4 | 113 |
| falls | 1 | 94 |
| stacks (geom.) | 1 | 0 |

</details>
