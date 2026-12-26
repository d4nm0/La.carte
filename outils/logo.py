# Logo La Carte : une seule description, exportée en SVG, PNG et icône Android
import subprocess,re
S=512/1288;u=lambda x,y:(round((x-322)*S,2),round((y-322)*S,2))
def P(cmd): # M/L/C/Z en coordonnées du dessin d'origine
    return re.sub(r'(-?[\d.]+),(-?[\d.]+)',lambda m:'%g,%g'%u(float(m[1]),float(m[2])),cmd)
REP='M966,492C1158,492 1313,647 1313,839C1313,1009 1170,1212 984,1393C974,1405 958,1405 948,1393C762,1212 619,1009 619,839C619,647 774,492 966,492Z'
def poly(*p):return 'M'+'L'.join('%g,%g'%q for q in p)+'Z'
B=[ # couches, moitié gauche puis droite : (forme, couleur haut, couleur bas)
 (poly((966,629),(966,682),(831,762),(784,735)),'#46b06c','#3ba565'),(poly((966,629),(966,682),(1101,762),(1148,735)),'#339a66','#2a8a5e'),
 (poly((784,735),(966,841),(966,894),(784,788)),'#379f66','#2f925f'),(poly((1148,735),(966,841),(966,894),(1148,788)),'#1b6c52','#1c684e'),
 (poly((784,815),(966,921),(966,975),(784,869)),'#329863','#2a895c'),(poly((1148,815),(966,921),(966,975),(1148,869)),'#1a654d','#1c674d'),
 (poly((784,896),(966,1003),(966,1057),(784,950)),'#2b9160','#25835a'),(poly((1148,896),(966,1003),(966,1057),(1148,950)),'#1b684f','#1c634c'),
 (poly((966,710),(899,752),(938,752),(938,797),(966,812)),'#40aa68','#379e63'),(poly((966,710),(1034,752),(994,752),(994,797),(966,812)),'#2a865d','#227a57')]
SOL=(*u(966,1404),round(78.5*S,2),round(46*S,2));FOND=['#29895f','#1c5f50','#0d3440']
def svg(rx,taille=512):
    d=''.join(f'<linearGradient id="g{i}" x1="0" y1="0" x2="0" y2="1"><stop stop-color="{a}"/><stop offset="1" stop-color="{b}"/></linearGradient>' for i,(_,a,b) in enumerate(B))
    return f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 512 512" width="{taille}" height="{taille}"><title>La Carte</title><defs><linearGradient id="f" x1="40" y1="20" x2="450" y2="480" gradientUnits="userSpaceOnUse"><stop stop-color="{FOND[0]}"/><stop offset=".5" stop-color="{FOND[1]}"/><stop offset="1" stop-color="{FOND[2]}"/></linearGradient>{d}</defs><rect width="512" height="512" rx="{rx}" fill="url(#f)"/><ellipse cx="{SOL[0]}" cy="{SOL[1]}" rx="{SOL[2]}" ry="{SOL[3]}" fill="#91eee9"/><path d="{P(REP)}" fill="#f4f7f7"/>'+''.join(f'<path d="{P(p)}" fill="url(#g{i})"/>' for i,(p,_,_) in enumerate(B))+'</svg>'
R='./';open(R+'logo.svg','w').write(svg(114));open('/tmp/plein.svg','w').write(svg(0))
def png(src,t,out):subprocess.run(['rsvg-convert','-w',str(t),'-h',str(t),src,'-o',R+out],check=True)
png(R+'logo.svg',192,'icone-192.png');png(R+'logo.svg',512,'icone-512.png');png('/tmp/plein.svg',180,'icone-180.png');png('/tmp/plein.svg',512,'icone-masque-512.png')
A='android/app/src/main/res/drawable/';T='<vector xmlns:android="http://schemas.android.com/apk/res/android" xmlns:aapt="http://schemas.android.com/aapt" android:width="108dp" android:height="108dp" android:viewportWidth="768" android:viewportHeight="768">\n'
G='    <group android:translateX="128" android:translateY="128">\n';p=lambda c,d,x='':f'        <path android:fillColor="{c}"{x} android:pathData="{d}" />\n'
def grad(d,x1,y1,x2,y2,C):return f'    <path android:pathData="{d}"><aapt:attr name="android:fillColor"><gradient android:type="linear" android:startX="{x1}" android:startY="{y1}" android:endX="{x2}" android:endY="{y2}">'+''.join(f'<item android:offset="{i/(len(C)-1):g}" android:color="{c.upper()}" />' for i,c in enumerate(C))+'</gradient></aapt:attr></path>\n'
open(A+'icone_fond.xml','w').write(T+grad('M0,0h768v768h-768z',168,148,578,608,FOND)+'</vector>\n')
x,y,a,b=SOL;ov=f'M{x-a:g},{y:g}A{a:g},{b:g} 0 1,1 {x+a:g},{y:g}A{a:g},{b:g} 0 1,1 {x-a:g},{y:g}Z'
def g2(q,c1,c2):
    Y=[float(v) for v in re.findall(r',(-?[\d.]+)',P(q))];return '    '+grad(P(q),0,min(Y),0,max(Y),[c1,c2])
open(A+'icone_avant.xml','w').write(T+G+p('#91EEE9',ov)+p('#F4F7F7',P(REP))+''.join(g2(*b) for b in B)+'    </group>\n</vector>\n')
open(A+'icone_mono.xml','w').write(T.replace(' xmlns:aapt="http://schemas.android.com/aapt"','')+G+p('#FFFFFF',P(REP)+''.join(P(q) for q,_,_ in B),' android:fillType="evenOdd"')+'    </group>\n</vector>\n')
