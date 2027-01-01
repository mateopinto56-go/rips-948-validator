# Changelog

## 0.3.0

A file that passed with 0.2.0 can give errors now. The new checks come from version 004 of the document of the Ministry; before, the program said nothing about them.

New, only with version 004 of the rules (the default). The page of each rule is in `rules/res-948-2026-v004.json`.

- What the patient paid. `valorPagoModerador` must be 1 or more when `conceptoRecaudo` is `02` or `03` (RVC060, not checked in `otrosServicios`) and 0 when it is `05` (RVC061), and eleven purposes of a consultation take no payment (RVC084). A warning if `numFEVPagoModerador` has a value when there is no payment (fields C20, P19, M22 and S15), if an advance, `04`, is in the RIPS (RVC092), or if `otrosServicios` has a value with `05` (field S14).
- Codes that exist, but not for that service. 17 of the 34 purposes are not valid in a consultation and one is not valid in a procedure; two causes are not valid in emergencies or hospital stays, and two ways of admission are not valid in hospital stays. The message lists the valid codes.
- The cause of death when the patient died (RVC042).
- Who ordered a device, a supply or a complementary service (RVC050).

Changed:

- What is wrong with a file that cannot be read is said in one line of Spanish, with the name of the file. The exit code is still 2.
- With a damaged copy of the rules or of the tables the program stops with exit code 2. Before, if the tables were missing, it could accept a CUPS code that does not exist.

`--json` keeps its shape, and the exit codes mean the same.

## 0.2.0

First release.
