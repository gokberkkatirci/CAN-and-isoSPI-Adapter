# Component selection and sourcing

This page covers the current revisions: the **Nano R4 adapter V3** (same parts as V2, which differs from R0E only in the isoSPI terminals) and the **Teensy 4.1 adapter T41-R0D** (same parts as T41-R0C except the isoSPI terminals). Every JLCPCB part on both BOMs was checked on its JLCPCB part page on **2026-11-24**, and the Nano parts again on **2026-12-23**. The quantities are availability snapshots, not reservations. Recheck stock when you order. Technical ratings come from the manufacturer datasheets, not from marketplace descriptions. The Nano R0E BOM was rechecked for a 10-board order on **2026-11-30**.

## Nano V2 stock check 2026-12-23

V3 uses the same parts, so this table applies to it too. Every line covers 10 boards. JLCPCB adds its own spares to the quote.

| Ref | MPN | JLCPCB | Per board | For 10 | Stock |
|---|---|---|---:|---:|---:|
| J1, J2 (THT) | KH-2.54FH-1X15P-H8.5 | [C2932676](https://jlcpcb.com/partdetail/C2932676) | 2 | 20 | 350 |
| T1, T2 | HM1238NLTP-CND | [C49230397](https://jlcpcb.com/partdetail/C49230397) | 2 | 20 | 729 |
| U2 | ISO1042DWR | [C1848126](https://jlcpcb.com/partdetail/C1848126) | 1 | 10 | 2,132 |
| U5 | TPS7A1650QDGNRQ1 | [C2832237](https://jlcpcb.com/partdetail/C2832237) | 1 | 10 | 2,451 |
| SW1 (THT) | EG1218 | [C273394](https://jlcpcb.com/partdetail/C273394) | 1 | 10 | 3,836 |
| U1 | ADBMS6822WCCSZ-RL | [C19190031](https://jlcpcb.com/partdetail/C19190031) | 1 | 10 | 4,687 |
| T3 | MXPP6-3K6110 | [C19943838](https://jlcpcb.com/partdetail/C19943838) | 1 | 10 | 5,178 |
| J3 (THT) | KF128-5.08-3P-AA | [C474953](https://jlcpcb.com/partdetail/C474953) | 1 | 10 | 17,377 |
| D1 | PESD2CANFD24V-TR | [C552486](https://jlcpcb.com/partdetail/C552486) | 1 | 10 | 19,531 |
| U4 | SN6505BDBVR | [C74518](https://jlcpcb.com/partdetail/C74518) | 1 | 10 | 25,253 |
| U3 | TPS2553DBVR | [C55266](https://jlcpcb.com/partdetail/C55266) | 1 | 10 | 28,936 |
| R10 | 1206W4F8202T5E | [C17979](https://jlcpcb.com/partdetail/C17979) | 1 | 10 | 47,053 |
| J4, J5 (THT) | KF128-5.08-2P-AA | [C474952](https://jlcpcb.com/partdetail/C474952) | 2 | 20 | 62,276 |
| R5, R6 | 1206W4F2400T5E | [C17961](https://jlcpcb.com/partdetail/C17961) | 2 | 20 | 102,448 |
| C3, C4, C9, C11, C13, C14 | CL31B106KAHNNNE | [C14860](https://jlcpcb.com/partdetail/C14860) | 6 | 60 | 892,644 |
| R9 | 1206W4F1003T5E | [C17900](https://jlcpcb.com/partdetail/C17900) | 1 | 10 | 983,789 |
| C1, C2, C5–C8, C10, C12 | CL31B104KBCNNNC | [C24497](https://jlcpcb.com/partdetail/C24497) | 8 | 80 | 1,189,378 |
| R3, R4 | RC1206FR-07100RL | [C137392](https://jlcpcb.com/partdetail/C137392) | 2 | 20 | 1,285,146 |
| R1, R2, R7, R8 | 1206W4F1002T5E | [C17902](https://jlcpcb.com/partdetail/C17902) | 4 | 40 | 1,753,235 |
| D2, D3 | SS14 | [C2480](https://jlcpcb.com/partdetail/C2480) | 2 | 20 | 2,658,474 |

**J4/J5 changed for V2.** The Phoenix 1715721 is down to 3 (C5183929). V2 uses the Cixi Kefa KF128-5.08-2P-AA ([C474952](https://jlcpcb.com/partdetail/C474952)), the 2-pole version of the part already used for J3. It has the same 5.08 mm pitch and fits the same holes. Going by the J3 dimensions, the body is 0.9 mm deeper than the Phoenix part and its wire side ends about 0.2 mm inside the board edge. It is rated 250 V / 24 A, and the placement and Gerbers stay the same. **Check the terminal's voltage rating against your system** before using the isoSPI port on a high-voltage pack.

## Stock check 2026-11-30 (Nano R0E, 10 boards)

Checked through JLCPCB's parts search for an order of 10 Nano boards, after the [BOM update](#nano-r0e-bom-update-2026-11-30). Every line covers the order. JLCPCB adds its own attrition spares to the quote.

| Ref | MPN | JLCPCB | Per board | For 10 | Stock |
|---|---|---|---:|---:|---:|
| U2 | ISO1042DWR | [C1848126](https://jlcpcb.com/partdetail/C1848126) | 1 | 10 | 83 |
| SW1 (THT) | EG1218 | [C273394](https://jlcpcb.com/partdetail/C273394) | 1 | 10 | 96 |
| T1, T2 | HM1238NLTP-CND | [C49230397](https://jlcpcb.com/partdetail/C49230397) | 2 | 20 | 749 |
| T3 | MXPP6-3K6110 | [C19943838](https://jlcpcb.com/partdetail/C19943838) | 1 | 10 | 1,820 |
| J4, J5 (THT) | Phoenix 1715721 (MKDS 1,5/ 2-5,08) | [C5183929](https://jlcpcb.com/partdetail/C5183929) | 2 | 20 | 2,457 |
| U5 | TPS7A1650QDGNRQ1 | [C2832237](https://jlcpcb.com/partdetail/C2832237) | 1 | 10 | 2,483 |
| U1 | ADBMS6822WCCSZ-RL | [C19190031](https://jlcpcb.com/partdetail/C19190031) | 1 | 10 | 4,986 |
| J1, J2 (THT) | KH-2.54FH-1X15P-H8.5 | [C2932676](https://jlcpcb.com/partdetail/C2932676) | 2 | 20 | 6,110 |
| J3 (THT) | KF128-5.08-3P-AA | [C474953](https://jlcpcb.com/partdetail/C474953) | 1 | 10 | 8,857 |
| U4 | SN6505BDBVR | [C74518](https://jlcpcb.com/partdetail/C74518) | 1 | 10 | 14,178 |
| D1 | PESD2CANFD24V-TR | [C552486](https://jlcpcb.com/partdetail/C552486) | 1 | 10 | 18,783 |
| U3 | TPS2553DBVR | [C55266](https://jlcpcb.com/partdetail/C55266) | 1 | 10 | 36,325 |
| R10 | 1206W4F8202T5E | [C17979](https://jlcpcb.com/partdetail/C17979) | 1 | 10 | 59,344 |
| R5, R6 | 1206W4F2400T5E | [C17961](https://jlcpcb.com/partdetail/C17961) | 2 | 20 | 66,494 |
| R9 | 1206W4F1003T5E | [C17900](https://jlcpcb.com/partdetail/C17900) | 1 | 10 | 885,332 |
| D2, D3 | SS14 | [C2480](https://jlcpcb.com/partdetail/C2480) | 2 | 20 | 965,236 |
| R3, R4 | RC1206FR-07100RL | [C137392](https://jlcpcb.com/partdetail/C137392) | 2 | 20 | 1,356,099 |
| C3, C4, C9, C11, C13, C14 | CL31B106KAHNNNE | [C14860](https://jlcpcb.com/partdetail/C14860) | 6 | 60 | 1,488,625 |
| R1, R2, R7, R8 | 1206W4F1002T5E | [C17902](https://jlcpcb.com/partdetail/C17902) | 4 | 40 | 1,886,599 |
| C1, C2, C5–C8, C10, C12 | CL31B104KBCNNNC | [C24497](https://jlcpcb.com/partdetail/C24497) | 8 | 80 | 2,100,182 |

**Recheck 2026-12-02:** every line still covers 10 boards. The quantities that moved most: EG1218 80 (now the scarcest), Phoenix 1715721 / C5183929 800 (from 2,457), ISO1042DWR 378 (from 83), HM1238NLTP 749.

ISO1042DWR was the part to watch on 2026-11-30: it fell from 206 to 83 in six days. ISO1042BDWR ([C2671499](https://jlcpcb.com/partdetail/C2671499)) has the same package and pinout if it runs out.

JLCPCB lists C552486 as "SC-70", but the Nexperia datasheet behind the listing is the SOT23 PESD2CANFD24V-T (pins 1 and 2 cathodes, pin 3 common), which matches the footprint.

The Teensy T41-R0D uses KF128-5.08-2P-AA (C474952) for its six isoSPI terminals, as V2 does (62,276 in stock on 2026-12-23). T41-R0C listed the Phoenix 1715721 as C480516, with only 2 left. The holes and placement are the same. The voltage-rating note for V2 above applies here too.

## Stock check 2026-11-24

All 41 JLCPCB parts are in stock. Quantities are per board. "Boards covered" is the stock divided by the quantity per board, for an order of one board type only; a mixed order shares the stock. The table is sorted with the scarcest part first.

| Part | MPN | JLCPCB | Nano | Teensy | Stock | Boards covered (Nano / Teensy) |
|---|---|---|---:|---:|---:|---|
| 120 Ω termination switch (THT) | EG1218 | [C273394](https://jlcpcb.com/partdetail/C273394) | 1 | 6 | 139 | 139 / 23 |
| Isolated CAN transceiver | ISO1042DWR | [C1848126](https://jlcpcb.com/partdetail/C1848126) | 1 | 6 | 206 | 206 / 34 |
| isoSPI terminal, 2-pole (THT; replaced in T41-R0D) | 1715721 | [C480516](https://jlcpcb.com/partdetail/C480516) | 2 | 6 | 485 | 242 / 80 |
| DSUB-9 female, vertical (THT) | DS1034-09FBN044 | [C19268322](https://jlcpcb.com/partdetail/C19268322) | — | 6 | 572 | — / 95 |
| **isoSPI transformer (new)** | HM1238NLTP-CND | [C49230397](https://jlcpcb.com/partdetail/C49230397) | 2 | 6 | 749 | 374 / 124 |
| Push-pull driver | SN6505BDBVR | [C74518](https://jlcpcb.com/partdetail/C74518) | 1 | 6 | 1,723 | 1,723 / 287 |
| **CAN supply transformer 1:1.1 (new)** | MXPP6-3K6110 | [C19943838](https://jlcpcb.com/partdetail/C19943838) | 1 | 6 | 1,948 | 1,948 / 324 |
| CAN terminal, 3-pole (THT) | 1715734 | [C480520](https://jlcpcb.com/partdetail/C480520) | 1 | — | 415 | 415 / — |
| **Isolated 5 V LDO (new)** | TPS7A1650QDGNRQ1 | [C2832237](https://jlcpcb.com/partdetail/C2832237) | 1 | 6 | 2,505 | 2,505 / 417 |
| USB D+/D− pogo pin | YTC1P-8535-01 | [C5221289](https://jlcpcb.com/partdetail/C5221289) | — | 2 | 1,000 | — / 500 |
| Green LED | KT-1206G | [C14641](https://jlcpcb.com/partdetail/C14641) | — | 8 | 8,763 | — / >1,000 |
| Dual isoSPI bridge | ADBMS6822WCCSZ-RL | [C19190031](https://jlcpcb.com/partdetail/C19190031) | 1 | 3 | 5,027 | >1,000 / >1,000 |
| CAN TVS | PESD2CANFD24V-TR | [C552486](https://jlcpcb.com/partdetail/C552486) | 1 | 6 | 13,296 | >1,000 / >1,000 |
| VBUS PTC fuse, 2 A | 1206L200PR | [C151163](https://jlcpcb.com/partdetail/C151163) | — | 1 | 3,776 | — / >1,000 |
| CAN FD controller | MCP2518FDT-E/SL | [C626758](https://jlcpcb.com/partdetail/C626758) | — | 3 | 14,438 | — / >1,000 |
| 240 Ω | 1206W4F2400T5E | [C17961](https://jlcpcb.com/partdetail/C17961) | 2 | 12 | 67,443 | >1,000 / >1,000 |
| 130 kΩ | 1206W4F1303T5E | [C82092](https://jlcpcb.com/partdetail/C82092) | — | 6 | 36,885 | — / >1,000 |
| CAN supply switch | TPS2553DBVR | [C55266](https://jlcpcb.com/partdetail/C55266) | 1 | 6 | 42,004 | >1,000 / >1,000 |
| Teensy socket 1 × 24, 8.5 mm (THT) | HC-PM254-8.5H-1x24PZ | [C41376163](https://jlcpcb.com/partdetail/C41376163) | — | 2 | 17,682 | — / >1,000 |
| 4.7 nF 2 kV shield capacitor | 1206B472K202NT | [C41017](https://jlcpcb.com/partdetail/C41017) | — | 7 | 93,945 | — / >1,000 |
| 40 MHz crystal | X322540MPB4SI | [C9010](https://jlcpcb.com/partdetail/C9010) | — | 3 | 40,424 | — / >1,000 |
| VBUS TVS | SMAJ5.0A | [C83329](https://jlcpcb.com/partdetail/C83329) | — | 1 | 23,471 | — / >1,000 |
| Red LED | KT-1206R | [C49018](https://jlcpcb.com/partdetail/C49018) | — | 1 | 23,475 | — / >1,000 |
| 2.2 kΩ | 1206W4F2201T5E | [C17948](https://jlcpcb.com/partdetail/C17948) | — | 7 | 190,806 | — / >1,000 |
| USB ESD | USBLC6-2SC6 | [C7519](https://jlcpcb.com/partdetail/C7519) | — | 1 | 34,912 | — / >1,000 |
| 22 pF | CC1206JKNPOCBN220 | [C107174](https://jlcpcb.com/partdetail/C107174) | — | 6 | 284,620 | — / >1,000 |
| 100 nF | CL31B104KBCNNNC | [C24497](https://jlcpcb.com/partdetail/C24497) | 8 | 47 | 2,272,919 | >1,000 / >1,000 |
| 5.1 kΩ | 1206W4F5101T5E | [C26033](https://jlcpcb.com/partdetail/C26033) | — | 2 | 119,041 | — / >1,000 |
| 82 kΩ | 1206W4F8202T5E | [C17979](https://jlcpcb.com/partdetail/C17979) | 1 | — | 62,441 | >1,000 / — |
| Schottky diode | B5819W SL | [C8598](https://jlcpcb.com/partdetail/C8598) | — | 13 | 916,109 | — / >1,000 |
| 10 kΩ | 1206W4F1002T5E | [C17902](https://jlcpcb.com/partdetail/C17902) | 4 | 19 | 1,564,617 | >1,000 / >1,000 |
| 1 µF | CL31B105KBHNNNE | [C1848](https://jlcpcb.com/partdetail/C1848) | — | 6 | 1,014,805 | — / >1,000 |
| 100 kΩ | 1206W4F1003T5E | [C17900](https://jlcpcb.com/partdetail/C17900) | 1 | 6 | 1,018,191 | >1,000 / >1,000 |
| 10 µF | CL31A106KBHNNNE | [C13585](https://jlcpcb.com/partdetail/C13585) | — | 20 | 3,902,427 | — / >1,000 |
| 10 µF | CL31B106KAHNNNE | [C14860](https://jlcpcb.com/partdetail/C14860) | 6 | — | 1,614,146 | >1,000 / — |
| 100 Ω | 1206W4F1000T5E | [C17901](https://jlcpcb.com/partdetail/C17901) | — | 6 | 1,701,105 | — / >1,000 |
| 1 MΩ | 1206W4F1004T5E | [C17927](https://jlcpcb.com/partdetail/C17927) | — | 7 | 2,432,314 | — / >1,000 |
| 1 kΩ | 1206W4F1001T5E | [C4410](https://jlcpcb.com/partdetail/C4410) | — | 4 | 1,720,488 | — / >1,000 |
| USB-C receptacle | TYPE-C-31-M-12 | [C165948](https://jlcpcb.com/partdetail/C165948) | — | 1 | 450,877 | — / >1,000 |
| Schottky diode | SS14 | [C2480](https://jlcpcb.com/partdetail/C2480) | 2 | — | 1,129,887 | >1,000 / — |
| 100 Ω | RC1206FR-07100RL | [C137392](https://jlcpcb.com/partdetail/C137392) | 2 | — | 1,958,288 | >1,000 / — |

The scarcest parts limit an order to about **23 Teensy boards** (EG1218) or **139 Nano boards**. That is enough for lab quantities. For a larger run, ISO1042BDWR ([C2671499](https://jlcpcb.com/partdetail/C2671499), 189 in stock) has the same SOIC-16W package and pinout as ISO1042DWR and can be added as a second source.

Every part is an Extended part, except for some of the passives. Assembly fees, minimum quantities and attrition are set in the quote. Use the exact C-code: an MPN text alone can match a different manufacturer.

## Changes for stock (R0E, T41-R0C)

The parts below replace parts that JLCPCB could no longer supply. The details are in the [R0E notes](r0e.md) and [T41-R0C notes](t41-r0c.md).

| Function | Before | Stock then | Now | Stock now |
|---|---|---:|---|---:|
| isoSPI transformer | Bourns SM91801AL-E (C26423704) | 1 | CND-tek HM1238NLTP ([C49230397](https://jlcpcb.com/partdetail/C49230397)) | 749 |
| CAN supply transformer | Würth 760390014 (C2802211) | 0 | Maxinmicro MXPP6-3K6110 ([C19943838](https://jlcpcb.com/partdetail/C19943838)) | 1,948 |
| Isolated 5 V LDO | TI TLV76750DGNR (C3752807) | 56 | TI TPS7A1650QDGNRQ1 ([C2832237](https://jlcpcb.com/partdetail/C2832237)) | 2,505 |

### isoSPI transformer: CND-tek HM1238NLTP

The isoSPI transformers were selected for **1,000 V DC working voltage with basic insulation**. This is a rating of the part, not of the board ([hardware plan](hardware-plan.md#requirements-and-selection)). The HM1238NLTP datasheet states:

- 1,000 V DC working voltage
- basic insulation per ISO 6469 / IEC 61558
- a 4,300 V DC hipot (1 mA, 60 s)
- a 1CT:1CT ± 2 % turns ratio, 300 µH minimum OCL, and −1.0 dB insertion loss from 0.1 to 60 MHz
- an operating range of −40 to +150 °C

These match the SM91801AL-E ratings that the design was built around. It is a single-channel, six-pin SMD part, 10.5 mm over the leads and 4.25 mm tall.

No JLCPCB-stocked isoSPI transformer with a 1 kV working rating had thousands in stock on 2026-11-24. A Sumida isoSPI transformer with several thousand in stock has no working-voltage rating in its datasheet. The Pulse HM2101NL/HM2103NL and Bourns SM91502AL state *functional* insulation only. None of these meet the requirement, so HM1238NLTP is the best stocked choice. Its 749 parts cover 124 Teensy boards or 374 Nano boards.

**Pinout (corrected 2026-12-21):** the centre taps are **pins 1 and 6**; the chip-side winding is 2–3 and the cable-side winding is 5–4. R0E and T41-R0C wrongly drove pins 1 and 6 and left 2 and 5 open; V2 and T41-R0D use 2/3 and 5/4 and leave the centre taps unconnected ([V2](v2.md) and [T41-R0D](t41-r0d.md) notes). The datasheet drawing has no pin-1 mark, but the 3.81/2.54 mm lead pitch lets the part fit only one way round. An isoSPI pair is differential and its polarity does not matter at the cable side. Still, check the part outline in JLCPCB's placement preview.

### CAN supply transformer: Maxinmicro MXPP6-3K6110

The MXPP6-3K6110 is a push-pull transformer for the SN6505 class. It has the same pinout as the Würth 760390014 (primary 1-2-3, secondary 4-5-6, centre taps on 2 and 5). It also has the same land pattern: a 7.1 × 6.55 mm body with three leads per side at 2.54 mm pitch and pads at ±4.57 mm. It is rated for 3 kV DC for 1 s between windings. The CAN barrier is a low-voltage functional barrier and needs no 1 kV continuous rating.

Its turns ratio is **1:1.1**, against 1:1.3 for the Würth part. With 5 V in, the secondary peak is about 5.5 V. After a B5819W drop of about 0.35 V, the LDO input is about 5.1 V at full load. The regulator therefore runs at or near dropout, and the ISO1042 bus side gets about 4.7–4.9 V at its 73 mA dominant maximum. That stays inside its 4.5–5.5 V range. At low USB voltage (4.75 V) the margin to 4.5 V is about 0.2 V. Measure VCC2 on every port at bring-up while the bus is dominant.

If the margin is too small, the **MXPP6-3K6130** ([C55233146](https://jlcpcb.com/partdetail/C55233146), 890 in stock) is the 1:1.3 member of the same family and is listed by JLCPCB in the same SMD-6P 7.1 × 6.6 mm package. Its datasheet was not available, so confirm its pinout before you substitute it.

### Isolated 5 V LDO: TI TPS7A1650QDGNRQ1

The TPS7A16-Q1 uses the same HVSSOP-8 (DGN) package as the TLV76750DGNR, with OUT on pin 1, GND on pin 4, EN on pin 5 and IN on pin 8. On the fixed 5 V version, pin 2 (FB/NC) and pin 6 have **no internal connection**, so the existing copper can stay: pin 2 remains on OUT and pin 6 on GND. PG (pin 3, open drain) and DELAY (pin 7) are left open, which the datasheet allows. EN is tied to IN, which meets the rule that V_EN must not exceed V_IN.

It is rated for 100 mA, with a current limit of at least 101 mA. The ISO1042 bus side takes at most 73 mA when dominant, and the port LED about 1.5 mA. The 10 µF input and output capacitors meet the datasheet minimum of 2.2 µF on the output. Dropout is 60 mV at 20 mA. The TPS7A16-Q1 costs about $4.80 against $0.80 for the TLV76750, which is acceptable for lab quantities.

### Nano R0E BOM update 2026-11-30

JLCPCB had only 3 of the Phoenix 1715734 CAN terminal and 2 of the 1715721 isoSPI terminal (listing C480516) left, and the Samtec Nano sockets had no JLCPCB code. These parts were replaced on the same footprints, so the copper and Gerbers did not change. All through-hole parts now carry a JLCPCB code, and the R0E order files include them for assembly.

- **J1, J2: Kinghelm KH-2.54FH-1X15P-H8.5** ([C2932676](https://jlcpcb.com/partdetail/C2932676)). 1 × 15 female header, 2.54 mm pitch, 8.5 mm tall, gold flash, 0.64 mm square contacts. The recommended Ø1.02 mm hole matches the 1.0 mm footprint holes. The Nano R4 with headers (ABX00143) plugs straight in.
- **J3: Cixi Kefa KF128-5.08-3P-AA** ([C474953](https://jlcpcb.com/partdetail/C474953)). No Phoenix 3-pole MKDS part is stocked. The KF128 has the same 5.08 mm pitch. Its 0.8 × 0.9 mm pins fit the 1.3 mm holes (the maker recommends 1.4 mm). The body is 10.7 mm deep and 14.1 mm tall, against 9.8 and 13.8 mm for the Phoenix part, and the pin row sits 5.3–5.4 mm from either face instead of 4.6 mm from the wire side. On the board the wire-side face moves about 0.8 mm toward the left edge and stays 0.5 mm inside it; no part sits behind it. Rated 250 V / 24 A (IEC) and 300 V (UL), enough for the low-voltage CAN port.
- **J4, J5: Phoenix 1715721, listing C5183929.** JLCPCB lists the same terminal a second time as "MKDS 1,5/ 2-5,08" ([C5183929](https://jlcpcb.com/partdetail/C5183929)). The datasheet attached to that listing is the Phoenix 1715721 sheet. Only the C-code changes.

## History

Earlier snapshots (2026-11-07 and 2026-11-08, for R0A–R0D and T41-R0A/R0B) are in the git history of this file.
