# B.6 rev 3 against rev 2 and B.5: parts and money per board. USD, unit price at about 10 pieces, read 2026-12-17.
# status: live = read from the distributor page or LCSC's product JSON that day; snippet = search-result text only;
# n/c = not checked (a placeholder price is still used in the sum and listed).
# Rev 3 changes against cost2.py: Q3-Q5 NTMFS5C628NLT1G; U11 priced at LCSC (the maker buys the SMD parts there);
# the 0805 divider values looked up; J2, J3, J7, J12 GlobTek 10 A 50 V jacks (J12 5.5 mm design, the owner's default);
# no XT30 parts; F2 priced as the 10 A part (the dearer of the two). The small-J12 option (O7) is priced as a delta.
B6 = [  # (refs, part, qty per board, unit USD, source, status)
 ("U3, U5", "Murata OKI-78SR-5/1.5-W36-C", 2, 10.8787, "LCSC C6134431", "live"),
 ("U11", "TI LM2937ES-8.0/NOPB (TO-263)", 1, 2.5329, "LCSC C2870296 (50 in stock)", "live"),
 ("U8, U9, U10", "TI LM74502DDFR", 3, 0.8938, "LCSC C3236215", "live"),
 ("U7", "TI UCC27524ADR", 1, 0.2499, "LCSC C185857", "live"),
 ("U4, U6", "TI SN74AHCT125N", 2, 0.6303, "LCSC C354152", "live"),
 ("U4, U6 sockets", "Assmann A 14-LC-TT", 2, 0.471, "Digi-Key MX", "live"),
 ("Q1-Q8", "onsemi NTMFS5C628NLT1G", 8, 0.5476, "LCSC C145537", "live"),
 ("D1, D2, D3", "Littelfuse SMBJ28CA", 3, 0.1777, "LCSC C151259", "live"),
 ("D4, D8", "Vishay SB560", 2, 0.4274, "LCSC C506560", "live"),
 ("D7", "1N5819", 1, 0.1434, "LCSC C145202", "live"),
 ("D9-D18", "1N4148", 10, 0.0321, "LCSC C917479", "live"),
 ("D5, D6", "BAT85", 2, 0.3117, "LCSC C5334431", "live"),
 ("LED1-LED3", "3 mm LED", 3, 0.0326, "LCSC C99771", "live"),
 ("F1", "Bourns MF-R300", 1, 0.2848, "LCSC C208487", "live"),
 ("F3, F4", "Bourns MF-R185", 2, 0.1424, "LCSC C208484", "live"),
 ("F2", "Littelfuse 0287010.PXCN (ATOF 10 A; the 7.5 A 028707.5PXCN is $0.1161)", 1, 0.1432, "LCSC C142683", "live"),
 ("XF2", "Keystone 3557-2", 1, 0.989, "Digi-Key MX 36-3557-2-ND", "live"),
 ("C15-C17", "Panasonic EEU-FR1V102", 3, 0.6516, "LCSC C128518", "live"),
 ("C22", "Nichicon UHE1H221MPD", 1, 0.46, "Digi-Key MX 493-1609-ND", "live"),
 ("C4", "100 uF 35 V electrolytic", 1, 0.0626, "LCSC C88754", "live"),
 ("C5, C7, C34", "22 uF 50 V electrolytic", 3, 0.0509, "LCSC C432364", "live"),
 ("C6", "470 uF 16 V general purpose", 1, 0.0885, "LCSC C432444", "live"),
 ("C8", "220 uF 16 V general purpose", 1, 0.0740, "LCSC C88757", "live"),
 ("C1, C11, C19, C23, C24, C35", "1 uF 50 V X7R 1206", 6, 0.0502, "LCSC C1848", "live"),
 ("C2, C12, C20", "0.47 uF 25 V X7R 0805", 3, 0.0253, "LCSC C15972", "live"),
 ("C3, C13, C21", "10 nF 50 V", 3, 0.0067, "LCSC C1710", "live"),
 ("C32", "22 nF 50 V", 1, 0.0078, "LCSC C1729", "live"),
 ("C14", "220 nF 50 V", 1, 0.0142, "LCSC C107131", "live"),
 ("C33", "33 nF 50 V", 1, 0.0077, "LCSC C107150", "live"),
 ("C18", "4.7 uF 50 V X7R 1210", 1, 0.1225, "LCSC C170099", "live"),
 ("C9, C10, C25-C31", "100 nF 50 V X7R 0805", 9, 0.0139, "LCSC C49678", "live"),
 ("R3-R5, R8-R11, R14-R42", "axial 1 % 0.25 W (one listing's price used for every value)", 36, 0.0171, "LCSC C172967", "live"),
 ("R2, R7, R13", "0805 10.0k 1 % 100 ppm", 3, 0.0035, "LCSC C84376", "live"),
 ("R1, R6", "0805 113k 1 % 100 ppm", 2, 0.0045, "LCSC C228262", "live"),
 ("R12", "0805 255k 1 % 100 ppm", 1, 0.0053, "LCSC C273871", "live"),
 ("J1", "Same Sky PJ-063AH", 1, 1.466, "Digi-Key MX 2161208", "live"),
 ("J2, J3, J7", "GlobTek JACK-C-PC-10A-RA(R) (J2, J3 OPEN; C taken)", 3, 3.186, "Digi-Key MX 1939-1086-ND", "live"),
 ("J12", "GlobTek JACK-L-PC-10A-RA(R) (5.5 mm design; part OPEN)", 1, 3.186, "Digi-Key MX", "live"),
 ("J4", "Wurth 691322310004 + plug 691361300004", 1, 0.631+1.996, "Digi-Key MX", "live"),
 ("J5, J6", "Wurth 691322310003 + plug 691361300003", 2, 0.513+1.573, "Digi-Key MX", "live"),
 ("J11", "Wurth 691322310002 + plug 691361300002", 1, 0.316+1.160, "Digi-Key MX", "live"),
 ("J10", "Phoenix 1715721", 1, 0.955, "Digi-Key MX", "live"),
 ("J8", "JST B2B-XH-A", 1, 0.0376, "LCSC", "live"),
 ("sound board", "Wurth 61301411821 1x14 female", 2, 0.80, "aggregator", "n/c"),
 ("J13", "male 1x10", 1, 0.0735, "LCSC C57369", "live"),
 ("J14-J18", "male 1x8", 5, 0.0445, "LCSC C5156616", "live"),
 ("J19", "male 2x18", 1, 0.212, "LCSC C168945", "live"),
 ("SW1, SW3, SW4", "Omron B3F-1000", 3, 0.0997, "LCSC", "live"),
 ("SW2", "Wurth 418117270904", 1, 1.127, "Digi-Key MX", "live"),
 ("H5-H8", "M2.5 x 8 standoff", 4, 0.436, "Digi-Key MX", "live"),
 ("H9-H12", "M3 x 11 standoff (steel)", 4, 0.32, "Digi-Key MX", "live"),
 ("H1-H12", "screws M2.5 / M3", 20, 0.0025, "LCSC (MOQ 100)", "live"),
]
B5 = [
 ("R1-R29", "axial 1 % 0.25 W", 26, 0.0171, "LCSC C172967", "live"),
 ("C1", "Panasonic EEU-FR1V471", 1, 0.73, "Digi-Key MX P14441-ND", "live"),
 ("C2", "470 uF 16 V general purpose", 1, 0.0885, "LCSC C432444", "live"),
 ("C3, C4", "100 nF radial", 2, 0.126, "LCSC C342794", "live"),
 ("C5", "22 uF 50 V", 1, 0.0509, "LCSC C432364", "live"),
 ("D1, D2", "BZX55C12", 2, 0.0764, "LCSC", "live"),
 ("D3", "1N5819", 1, 0.1434, "LCSC C145202", "live"),
 ("D4", "SB560", 1, 0.4274, "LCSC C506560", "live"),
 ("D5, D6", "BAT85", 2, 0.3117, "LCSC C5334431", "live"),
 ("LED1", "LED", 1, 0.0326, "LCSC C99771", "live"),
 ("F1", "MF-R300", 1, 0.2848, "LCSC C208487", "live"),
 ("F2", "MF-R500", 1, 0.4505, "LCSC", "live"),
 ("Q1, Q3", "IRF4905PBF", 2, 0.502, "LCSC", "live"),
 ("Q2", "IRLZ44NPBF", 1, 0.620, "LCSC", "live"),
 ("U4", "SN74AHCT125N", 1, 0.6303, "LCSC C354152", "live"),
 ("U3", "OKI-78SR-5/1.5-W36-C", 1, 10.8787, "LCSC C6134431", "live"),
 ("J1", "Wurth 694106301002", 1, 0.922, "Digi-Key MX", "live"),
 ("J1B, J2, J10", "Phoenix 1715721", 3, 0.955, "Digi-Key MX", "live"),
 ("J7", "Wurth 694108301002", 1, 0.922, "Digi-Key MX", "live"),
 ("J3", "JST B3B-XH-A", 1, 0.0484, "LCSC", "live"),
 ("J8", "JST B2B-XH-A", 1, 0.0376, "LCSC", "live"),
 ("J4", "Wurth 691322310004 + plug", 1, 0.631+1.996, "Digi-Key MX", "live"),
 ("J5, J6", "Wurth 691322310003 + plug", 2, 0.513+1.573, "Digi-Key MX", "live"),
 ("J11", "Wurth 691322310002 + plug", 1, 0.316+1.160, "Digi-Key MX", "live"),
 ("SW1", "B3F-1000", 1, 0.0997, "LCSC", "live"),
 ("SW2", "Wurth 418117270904", 1, 1.127, "Digi-Key MX", "live"),
 ("U4 socket", "A 14-LC-TT", 1, 0.471, "Digi-Key MX", "live"),
 ("U1", "Wurth 61302011821 1x20 female", 2, 0.88, "Digi-Key MX", "live"),
 ("U2", "1x11 female", 2, 0.145, "LCSC C2932674", "live"),
 ("H5-H8", "M2.5 x 8 standoff", 4, 0.436, "Digi-Key MX", "live"),
 ("H1-H8", "screws", 12, 0.0025, "LCSC (MOQ 100)", "live"),
]
LEADS6 = [  # per unit, off the board; the 5.5 mm J12 design with the kit's fridge lead re-terminated (worst case)
 ("UV lead", "PP3-002AH x2 (5.5 x 2.1, both ends)", 1, 1.724*2, "Digi-Key MX CP3-002AH-ND", "live"),
 ("UV lead", "16 AWG 2-core, 1.5 m taken", 1.5, 1.10, "search snippets 0.74-1.46/m", "snippet"),
 ("UV strip, unused end", "PP3-002AH used as a blind plug, ends sealed with heat-shrink", 1, 1.724, "Digi-Key MX", "live"),
 ("fridge lead (kit's, reused)", "re-termination plug PP3-002BH, only if the kit plug is wired in or 2.1 mm", 1, 1.724, "Digi-Key MX CP3-002BH-ND", "live"),
 ("labels and coloured heat-shrink", "violet (UV) and yellow (fridge), both leads", 1, 1.00, "-", "n/c"),
]
def tot(lst, name):
    n = sum(q for _,_,q,_,_,_ in lst); money = sum(q*p for _,_,q,p,_,_ in lst)
    nc = [(r,p,q*pr) for r,p,q,pr,_,s in lst if s != "live"]
    print(f"{name}: {len(lst)} lines, {n:g} parts, ${money:.2f} per board, ${6*money:.2f} for 6;  not live: " + "; ".join(f"{r} {p} ${m:.2f}" for r,p,m in nc))
    return n, money
print("B.6 rev 3 lines:")
for r,p,q,pr,src,s in B6: print(f"  {r:32s} {p:70s} x{q:<3g} ${pr:.4f} = ${q*pr:7.3f}  {src} [{s}]")
n6, m6 = tot(B6, "B.6 rev 3 on board")
n5, m5 = tot(B5, "B.5 on board")
print(f"change against B.5: {n6-n5:+g} parts, {len(B6)-len(B5):+d} lines, ${m6-m5:+.2f} per board, ${6*(m6-m5):+.2f} for 6")
R2_BOARD, R2_LINES, R2_PARTS = 74.50, 51, 174
print(f"change against rev 2 ($74.50, 51 lines, 174 parts): ${m6-R2_BOARD:+.2f} per board, ${6*(m6-R2_BOARD):+.2f} for 6; lines {len(B6)-R2_LINES:+d}; parts {n6-R2_PARTS:+g}")
parts = {
 "Q3-Q5 CSD18536KCS -> NTMFS5C628NLT1G": 3*0.5476 - 3*4.01,
 "U11 Digi-Key $2.43 -> LCSC $2.5329": 2.5329 - 2.43,
 "J2, J3 PJ-063AH -> GlobTek JACK-C": 2*(3.186-1.466),
 "J7 PJ-063BH -> GlobTek JACK-C": 3.186-1.466,
 "J12 XT30PW-F -> GlobTek JACK-L": 3.186-0.317,
 "F2 7.5 A -> 10 A priced": 0.1432-0.1161,
 "divider resistors, real values": 3*0.0035+2*0.0045+0.0053 - 6*0.0035,
}
for k,v in parts.items(): print(f"  rev 2 -> rev 3: {k}: ${v:+.2f}")
print(f"  sum of the listed moves: ${sum(parts.values()):+.2f}")
nl, ml = tot(LEADS6, "B.6 rev 3 leads")
print(f"rev 2 leads were $8.39 per unit: change ${ml-8.39:+.2f}")
o7_board = 0.678 - 3.186
o7_lead = 2.056 - 1.724
print(f"option O7 (J12 = Same Sky PJ-031DH, 1.3 mm pin; fridge lead re-terminated with PP3-002D; J7 = JACK-L, same price; UV lead board end PP3-002BH, same price):")
print(f"  board ${o7_board:+.2f} -> ${m6+o7_board:.2f} per board, ${6*(m6+o7_board):.2f} for 6; leads ${o7_lead:+.2f} -> ${ml+o7_lead:.2f} per unit")
print(f"  (if the kit's plug is kept, as with a detachable 5.5 x 2.5 plug in the default design, the re-termination plug line ${1.724:.2f} drops out)")
