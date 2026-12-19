# B.6 rev 2 against B.5: parts and money per board. USD, unit price at about 10 pieces, read 2026-12-17.
# status: live = read from the distributor page or LCSC's product JSON that day; snippet = search-result text only;
# n/c = not checked (a placeholder price is still used in the sum and listed).
B6 = [  # (refs, part, qty per board, unit USD, source, status)
 ("U3, U5", "Murata OKI-78SR-5/1.5-W36-C", 2, 10.8787, "LCSC C6134431", "live"),
 ("U11", "TI LM2937ES-8.0/NOPB (TO-263)", 1, 2.43, "Digi-Key MX LM2937ES-8.0/NOPB-ND", "live"),
 ("U8, U9, U10", "TI LM74502DDFR", 3, 0.8938, "LCSC C3236215", "live"),
 ("U7", "TI UCC27524ADR", 1, 0.2499, "LCSC C185857", "live"),
 ("U4, U6", "TI SN74AHCT125N", 2, 0.6303, "LCSC C354152", "live"),
 ("U4, U6 sockets", "Assmann A 14-LC-TT", 2, 0.471, "Digi-Key MX", "live"),
 ("Q3, Q4, Q5", "TI CSD18536KCS", 3, 4.01, "Digi-Key MX 296-47185-ND", "live"),
 ("Q1, Q2, Q6, Q7, Q8", "onsemi NTMFS5C628NLT1G", 5, 0.5476, "LCSC C145537", "live"),
 ("D1, D2, D3", "Littelfuse SMBJ28CA", 3, 0.1777, "LCSC C151259", "live"),
 ("D4, D8", "Vishay SB560", 2, 0.4274, "LCSC C506560", "live"),
 ("D7", "1N5819", 1, 0.1434, "LCSC C145202", "live"),
 ("D9-D18", "1N4148", 10, 0.0321, "LCSC C917479", "live"),
 ("D5, D6", "BAT85", 2, 0.3117, "LCSC C5334431", "live"),
 ("LED1-LED3", "3 mm LED", 3, 0.0326, "LCSC C99771", "live"),
 ("F1", "Bourns MF-R300", 1, 0.2848, "LCSC C208487", "live"),
 ("F3, F4", "Bourns MF-R185", 2, 0.1424, "LCSC C208484", "live"),
 ("F2", "Littelfuse 028707.5PXCN (ATOF 7.5 A)", 1, 0.1161, "LCSC C142688", "live"),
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
 ("R1, R2, R6, R7, R12, R13", "0805 1 % (113k and 255k values not checked)", 6, 0.0035, "LCSC C84376", "live"),
 ("J1, J2, J3", "Same Sky PJ-063AH (J2, J3 OPEN; AH taken)", 3, 1.466, "Digi-Key MX 2161208", "live"),
 ("J7", "Same Sky PJ-063BH", 1, 1.466, "Digi-Key MX 2161209", "live"),
 ("J12", "Amass XT30PW-F", 1, 0.317, "LCSC C2913282", "live"),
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
LEADS6 = [
 ("UV lead", "PP3-002BH + PP3-002AH", 1, 1.724*2, "Digi-Key MX", "live"),
 ("UV lead", "16 AWG 2-core, 1.5 m taken", 1.5, 1.10, "search snippets 0.74-1.46/m", "snippet"),
 ("fridge lead + pigtail", "XT30U-M x2, XT30U-F x1", 1, 2*0.231+0.2075, "LCSC C99101 / C99102", "live"),
 ("fridge lead", "18 AWG 2-core, 1.5 m taken", 1.5, 1.08, "Digi-Key MX", "live"),
 ("fridge pigtail", "5.5 mm barrel plug (inner size to measure) + adhesive heat-shrink", 1, 1.00, "-", "n/c"),
]
def tot(lst, name):
    n = sum(q for _,_,q,_,_,_ in lst); money = sum(q*p for _,_,q,p,_,_ in lst)
    nc = [(r,p,q*pr) for r,p,q,pr,_,s in lst if s != "live"]
    print(f"{name}: {len(lst)} lines, {n:g} parts, ${money:.2f} per board, ${6*money:.2f} for 6;  not live: " + "; ".join(f"{r} {p} ${m:.2f}" for r,p,m in nc))
    return n, money
print("B.6 rev 2 lines:")
for r,p,q,pr,src,s in B6: print(f"  {r:32s} {p:55s} x{q:<3g} ${pr:.4f} = ${q*pr:7.3f}  {src} [{s}]")
n6, m6 = tot(B6, "B.6 on board")
n5, m5 = tot(B5, "B.5 on board")
print(f"change: {n6-n5:+g} parts, {len(B6)-len(B5):+d} lines, ${m6-m5:+.2f} per board, ${6*(m6-m5):+.2f} for 6")
nl, ml = tot(LEADS6, "B.6 leads")
# biggest contributors to the change
groups = {"two OKI regulators (one more than B.5)":10.8787,
          "three CSD18536KCS":3*4.01, "five NTMFS5C628NL":5*0.5476, "three LM74502":3*0.8938,
          "LM2937 U11":2.43, "UCC27524A":0.2499, "power connectors: B.6 J1, J2, J3, J7 (PJ-063) + J12 (XT30) vs B.5 J1, J7 (Wurth jacks) + J1B, J2 (Phoenix); J10 is in both": 4*1.466+0.317-(2*0.922+2*0.955)}
for k,v in groups.items(): print(f"  {k}: ${v:.2f}")
# what rev 1 would have cost for the 5 small FETs and the fuse
print(f"rev 1 -> rev 2 on the 5 small FETs: 5 x CSD18536KCS ${5*4.01:.2f} -> ${5*0.5476:.2f} (saves ${5*4.01-5*0.5476:.2f} per board)")
print(f"rev 2 adds U11 + C35 + R42 (+C34 22 uF): ${2.43+0.0502+0.0171+0.0509:.2f}")
