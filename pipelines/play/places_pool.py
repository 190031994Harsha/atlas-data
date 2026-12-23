"""The hand-made choice for "Where is this?": what can be recognised in a picture 20 to 30 km wide.

One line per place: id | kind | r | extra. Without `r` the default of the kind counts. Extra, all optional, separated by blanks:
  z= zoom   p= pitch   b= bearing   v=lon,lat  centre of the view (up to 2 km from the place)   sea= compass direction of the open sea
  en=, te= name (blank written as _) where `out/` has none or a clumsy one
Levels: 1 unmistakable from above, 2 known towns and big landscapes, 3 sights with a landscape, 4 towns, 5 hard.
"""
LISTS = {1: """
o:w63133082 | beach | 8 | sea=125
o:w562030077 | beach | | sea=120
t:251746 | town | 10 | b=-60
o:w146363785 | dam | | b=-50
t:251757 | town | 10 |
t:251772 | town | 10 | b=20
t:251725 | town | 10 | b=-10
wd:Q5302740 | dam | | b=160
t:251789 | town | 10 | b=-20
t:251731 | town | 10 | sea=90
t:248121 | town | 10 | b=0 p=58
o:r21203626 | temple | 8 | b=10 p=60
t:251782 | town | 10 | b=-30
t:248112 | town | 10 | b=25
t:251700 | town | 10 | b=130
t:251709 | town | 10 | b=-40
t:251739 | town | 10 | b=140
t:251766 | town | 10 | b=100
t:251795 | town | 10 | b=65
o:w135953153 | dam | 10 | b=-60 p=60
o:w101362710 | dam | 10 | b=-130 p=58
o:w144524995 | island | 12 | b=30
p:polavaram | dam | 10 | b=-20 p=58
o:r20305007 | lake | 15 | b=-40 te=పులిచింతల_జలాశయం en=Pulichintala_Reservoir
o:n4523313979 | fort | 8 | b=70 p=60
o:r12896752 | delta | 25 | z=11 b=150
o:w135417091 | lake | 20 | z=11 b=-20
wd:Q708366 | lake | 25 | z=11.3 b=30 v=80.158,13.566
o:r14697169 | island | 10 | b=30
o:r14697187 | forest | 12 | b=60
o:w1104209060 | temple | 10 | b=150
o:n11033768823 | delta | 15 | b=200 en=Hamsaladeevi,_mouth_of_the_Krishna
t:x-amaravati | town | 12 | b=15
o:r9282307 | forest | 20 | b=-40 p=60
wd:Q21855118 | dam | 12 | b=-80 p=55
wd:Q6361260 | dam | 12 | b=-60
o:w116300109 | lake | 8 | b=100 en=Velugodu_Reservoir te=వెలుగోడు_జలాశయం
o:r17320558 | lake | 10 | b=-30 te=గుండ్లకమ్మ_జలాశయం
o:w638323598 | lake | 10 | b=30
o:r1579454 | lake | 12 | b=20 te=ఏలేరు_జలాశయం
o:w58610304 | lake | 8 | b=60 te=కంభం_చెరువు
p:krishnapatnam-port-phase-2 | port | 8 | sea=90 en=Krishnapatnam_port te=కృష్ణపట్నం_పోర్టు
wd:Q30039442 | lighthouse | 8 | sea=120
p:machilipatnam-port | port | 8 | sea=110
o:w395601296 | beach | 8 | sea=110 te=ఉప్పాడ_బీచ్
wd:Q3536505 | hill | 15 | b=30 p=60
o:w497204232 | fort | 8 | b=80 p=58
o:w115877871 | lake | 10 | b=-30 te=రైవాడ_జలాశయం p=58
wd:Q7688149 | lake | 10 | b=-20 p=58
o:w557959371 | lake | 10 | b=40 te=శ్రీ_పోతులూరి_వీరబ్రహ్మేంద్రస్వామి_జలాశయం en=Sri_Pothuluri_Veerabrahmendra_Swamy_Reservoir
o:w195784001 | lake | 8 | b=-70 te=మైలవరం_జలాశయం
o:w646244304 | dam | | b=-80 te=సుంకేశుల_బ్యారేజీ
o:r1619498 | lake | 8 | b=70 te=కనిగిరి_జలాశయం
o:w173682697 | dam | 10 | b=20 p=60 te=డొంకరాయి_డ్యామ్
o:w1214067085 | lake | 10 | b=-30 p=58 te=తాండవ_జలాశయం
o:w324949539 | lake | 8 | b=20 te=మద్దువలస_జలాశయం
m:4731 | river | 10 | b=-40 p=58
o:w45739536 | lake | 12 | b=40 p=60 te=ఎగువ_సీలేరు_జలాశయం en=Upper_Sileru_Reservoir
t:251750 | town | 10 | b=120
t:251742 | town | 8 | b=170
t:251696 | town | 8 | sea=120
""", 2: """
t:251792 | town | 10 |
t:251758 | town | 10 |
t:251778 | town | 10 |
t:248122 | town | 10 |
t:251741 | town | 10 |
t:248118 | town | 10 |
t:248119 | town | 10 | p=57
t:248113 | town | 10 |
t:251763 | town | 10 | sea=140
t:248115 | town | 10 |
t:251747 | town | 10 |
t:251755 | town | 10 |
t:251740 | town | |
t:248114 | town | |
t:251738 | town | |
t:251756 | town | |
t:251787 | town | |
t:251786 | town | | p=57
t:248116 | town | | p=57
t:251722 | town | |
t:251735 | town | |
t:251760 | town | |
t:251770 | town | | sea=90
t:248124 | town | | p=57
t:251762 | town | |
t:251761 | town | |
t:263068 | town | |
t:251754 | town | | p=57
t:251695 | town | | sea=130
t:251751 | town | |
t:253254 | town | | p=57
t:251701 | town | | p=57
t:251716 | town | | p=57
t:253102 | town | |
t:251752 | town | |
t:248111 | town | |
o:r8493779 | lake | 8 | en=Rallapadu_Reservoir b=30
o:w1257716716 | lake | 8 | b=-20 p=57
o:w117102109 | lake | 8 | b=-60 te=మోపాడు_జలాశయం p=57
o:w115707393 | lake | 8 | b=0
o:w1212946148 | lake | 8 | b=-20 en=Thotapalli_Reservoir te=తోటపల్లి_జలాశయం
o:w178103361 | dam | 8 | b=20
o:r9225466 | lake | 8 | b=-30 te=వెలిగల్లు_జలాశయం p=57
o:w164753508 | lake | 8 | b=40
o:w366485790 | lake | 8 | b=40 te=కణేకల్లు_చెరువు en=Kanekal_Tank
m:4732 | river | 10 | b=20 p=57
m:4847 | hill | 10 | b=-30 p=60
m:5171 | river | 8 | b=-60
p:ramayapatnam-port | port | 8 | sea=95
p:juvvaladinne-fishing-harbour | port | 8 | sea=90
o:n11075656570 | beach | 8 | sea=130 te=భావనపాడు_బీచ్
o:n13204709673 | beach | 8 | sea=90
o:w258895497 | beach | 8 | sea=140 en=Vadarevu_Beach te=వాడరేవు_బీచ్
o:w396722471 | beach | 8 | sea=110 en=Kothapatnam_Beach te=కొత్తపట్నం_బీచ్
m:5037 | river | 10 | b=200
m:4926 | river | 10 | b=-20
o:w385832915 | dam | 10 | b=-30 en=Penna_Ahobilam_Balancing_Reservoir te=పెన్న_అహోబిలం_జలాశయం
o:w824613048 | lake | 8 | b=-40 te=గోరకల్లు_జలాశయం en=Gorakallu_Reservoir
m:6063 | river | 8 |
t:296259 | town | |
t:257831 | town | |
t:253273 | town | |
""", 3: """
wd:Q24948232 | buddhist | 8 | b=-70
o:w168016998 | temple | | b=20
o:w456102340 | temple | | b=-40 p=58
o:n1170786460 | waterfall | | b=-20
wd:Q16924560 | buddhist | | b=40
o:w1247322369 | fort | | b=50 p=60
o:w1234479694 | fort | | b=-40 p=60
o:w223595125 | monument | | b=160
wd:Q18171046 | buddhist | | b=100
o:w1243726369 | temple | | b=20 p=58
o:r21115365 | forest | 15 | b=30 p=58
o:r9332867 | forest | 8 | b=60 p=60
wd:Q33267511 | lake | 8 | b=-20
wd:Q7162316 | hill | 8 | b=-60 p=60
o:n13088088272 | temple | | b=-20 p=58
o:w1261303120 | hill | | sea=110 p=58
wd:Q17198871 | island | | b=-70
o:n243711625 | fort | | b=30 p=60
o:n3986411584 | temple | | sea=150
o:w395842217 | temple | | b=-20
wd:Q113560234 | fort | | b=30 p=58
o:n12483070267 | fort | | b=-50 p=60
o:r11337533 | fort | | b=20 p=60
o:w322960645 | fort | | b=-30 p=60
wd:Q18170624 | fort | | b=-60 p=60
o:w1247336003 | fort | | b=-30 p=58
o:w830928039 | temple | | b=20 p=58
wd:Q106606477 | temple | 8 | b=60 p=60
o:w1258892558 | temple | | b=20 p=58
wd:Q19895539 | temple | | b=-50 p=58
wd:Q17351079 | temple | | b=20 p=57
o:w253664553 | temple | | b=80 p=60
o:n11306451097 | cave | | b=-30 p=60
o:r20277453 | beach | | sea=110
o:n370284781 | waterfall | | b=-20 p=60
wd:Q6758767 | hill | 8 | b=-20 p=60
o:n245640761 | hill | 8 | b=20 p=60
o:n3085811995 | hill | 8 | b=-40 p=60
wd:Q2012032 | bridge | | b=-20
o:n370599351 | waterfall | 8 | b=30 p=60
o:w158320187 | temple | | b=40
o:w671049172 | forest | 12 | b=30 p=60
wd:Q3895706 | forest | 15 | b=-30 p=60
o:n11704152394 | waterfall | | b=-20 p=60
o:n4294978201 | temple | | b=-10
o:n11392493324 | cave | | b=30 p=60
o:n732234962 | hill | 8 | b=-40 p=60
o:w397989468 | temple | | b=40 p=60
wd:Q22330090 | buddhist | | b=-20
o:w456834637 | buddhist | | b=20 p=57
o:r21123057 | forest | 12 | b=-20 p=60
o:n4523782074 | cave | | b=20
o:w671021672 | forest | 8 | b=-30
o:w782449328 | temple | | b=60 p=58
wd:Q130260013 | temple | | b=40
wd:Q7784222 | park | | b=20 p=58
wd:Q5267559 | temple | | b=40 p=58
wd:Q18171029 | temple | | sea=140
wd:Q28170026 | temple | | b=-30
o:n5451568356 | temple | | b=-20
wd:Q24948627 | temple | | b=-20
wd:Q107417317 | buddhist | | b=-30
o:w1090436375 | temple | | b=30
""", 4: """
t:251743 | town | |
t:253167 | town | |
t:248125 | town | | p=57
t:248117 | town | | p=57
t:251759 | town | |
t:253169 | town | |
t:251745 | town | |
t:251768 | town | |
t:257906 | town | |
t:251727 | town | |
t:251702 | town | |
t:251753 | town | |
t:248120 | town | |
t:248126 | town | | p=57
t:251732 | town | |
t:277319 | town | |
t:251728 | town | |
t:251774 | town | |
t:248123 | town | |
t:251703 | town | | p=57
t:257868 | town | |
t:254923 | town | |
t:251780 | town | |
t:253270 | town | |
t:254922 | town | |
t:251737 | town | |
t:251733 | town | |
t:254924 | town | |
t:251699 | town | |
t:296260 | town | |
t:253295 | town | |
t:257869 | town | | p=57
t:296257 | town | |
t:296263 | town | |
t:251781 | town | |
t:251799 | town | |
t:253272 | town | |
t:299716 | town | |
t:296261 | town | |
t:258033 | town | |
t:253252 | town | |
t:299715 | town | |
t:257967 | town | |
t:253297 | town | |
t:253253 | town | | p=57
t:251711 | town | |
t:277315 | town | |
m:5386 | town | | p=57
m:4789 | town | | p=57
m:4831 | town | | p=57
m:5317 | town | |
m:4773 | town | |
m:4995 | town | |
m:5290 | town | |
m:5296 | town | |
m:4943 | town | | b=140
m:4937 | town | | b=-30
m:5097 | town | |
m:4776 | town | | p=57
m:4780 | town | | sea=130
m:5088 | river | 8 | b=20
m:4930 | town | | b=60
m:4931 | town | | b=140
m:5226 | river | 8 |
m:5173 | town | |
""", 5: """
m:4771 | town | |
m:4808 | town | | p=58
m:4769 | town | |
m:4843 | hill | | p=58
m:4887 | town | | p=57
m:7562 | hill | | p=60
m:4850 | hill | | p=60
m:5235 | town | | p=57
m:5368 | town | | p=57
m:5372 | town | | p=57
m:5208 | town | |
m:5199 | town | | p=57
m:5207 | town | |
m:5245 | town | | p=57
m:5402 | town | |
m:5382 | town | | p=57
m:5408 | town | | p=57
m:5428 | town | |
m:5175 | town | | p=57
m:5172 | town | |
m:5117 | town | |
m:5099 | town | | p=57
m:5145 | town | | p=57
m:5098 | town | | p=57
m:5143 | town | |
m:5129 | town | |
m:5127 | town | |
m:5089 | town | |
m:5043 | town | |
m:5042 | town | | p=57
m:5046 | town | | p=57
m:4992 | town | |
m:4999 | town | |
m:4996 | town | |
m:5035 | town | |
m:5033 | town | |
m:5019 | town | |
m:4735 | river | 8 |
m:4948 | town | | p=57
m:4980 | river | 8 |
m:4928 | river | 8 |
m:4896 | town | |
m:4901 | town | |
m:4940 | river | 8 | b=150
m:4859 | town | | p=57
m:4852 | town | | p=57
m:4874 | town | |
m:4794 | river | 8 |
m:4781 | town | | sea=130
m:4824 | town | | p=57
o:n12912568588 | beach | 8 | sea=140 te=చింతపల్లి_బీచ్
m:5270 | town | |
m:5255 | town | |
m:5297 | town | | p=57
m:5281 | town | |
m:5303 | town | |
m:5300 | town | |
m:5328 | town | |
m:5319 | river | 8 |
m:5327 | town | |
m:5345 | town | | p=57
m:5349 | town | |
m:5339 | town | | p=57
o:n243711653 | temple | | b=20 p=57
o:n4115259592 | temple | | b=20
m:4770 | hill | 10 | b=30 p=60
m:4888 | hill | 10 | b=20 p=60
"""}
