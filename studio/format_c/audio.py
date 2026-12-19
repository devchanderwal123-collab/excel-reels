import numpy as np,wave
SR=44100;D=16.5;N=int(SR*D);o=np.zeros(N);rng=np.random.default_rng(8)
def tt(d):return np.arange(int(SR*d))/SR
def add(x,at,g):
    i=int(at*SR)
    if 0<=i<N:n=min(len(x),N-i);o[i:i+n]+=x[:n]*g
mf=lambda m:440*2**((m-69)/12)
b=60/118
ch=[[50,57,60,65],[58,62,65,69],[53,57,60,64],[48,55,58,64]]
duck=np.ones(N);pads=np.zeros(N)
for bar in range(int(D/(4*b))+1):
    t0=bar*4*b;c=ch[bar%4];t=tt(4*b+.3)
    p=sum(np.sin(2*np.pi*mf(m)*t+k)+.4*np.sin(2*np.pi*mf(m)*1.004*t)+.25*np.sin(4*np.pi*mf(m)*t) for k,m in enumerate(c))*np.minimum(1,t/.15)*np.minimum(1,(t[-1]-t)/.3)
    i=int(t0*SR);n=max(0,min(len(p),N-i));pads[i:i+n]+=p[:n]*.045
    for k in range(4):
        at=t0+k*b;kt=tt(.3)
        add(np.sin(2*np.pi*(48*kt+3.2*(1-np.exp(-kt*28))))*np.exp(-kt*9),at,.6)
        i=int(at*SR);n=min(int(.28*SR),N-i)
        if n>0:duck[i:i+n]=np.minimum(duck[i:i+n],.3+.7*np.arange(n)/(.28*SR))
        bt=tt(b*.45);add(np.tanh(2*np.sin(2*np.pi*mf(c[0]-24)*bt))*np.exp(-bt*5),at+b/2,.22)
        h=tt(.05);add(np.diff(rng.standard_normal(len(h)),prepend=0)*np.exp(-h*90),at+b/2,.07)
        if k%2:
            s=tt(.16);add(rng.standard_normal(len(s))*np.exp(-s*28),at,.11)
    if t0>1:
        for k,st in enumerate([0,1.5,2.5,3]):
            f=mf(c[(k+bar)%4]+12);x=tt(.5);add((np.sin(2*np.pi*f*x)+.3*np.sin(4*np.pi*f*x))*np.exp(-x*8),t0+st*b,.12)
o+=pads*duck;o*=.6
def whoosh(at):
    t=tt(.55);n=np.convolve(rng.standard_normal(len(t)),np.ones(14)/14,"same");add(n*np.sin(np.pi*t/.55)**2,at-.28,.55)
def click(at,g=.45):
    t=tt(.05);add((np.sin(2*np.pi*1900*t)+.5*rng.standard_normal(len(t)))*np.exp(-t*130),at,g)
def pop(at):
    t=tt(.12);add(np.sin(2*np.pi*(620*t+12*(1-np.exp(-t*40))))*np.exp(-t*32),at,.28)
# times come from EVENTS() in stage.html
BOOT,FILL,LOW,LIST,MAIL=1.59,3.07,8.48,9.84,12.1
for x in (.8,13.1):whoosh(x)
for x in (4.95,6.61,8.23,MAIL,14.65):click(x)
t=.25
while t<11.4:
    click(t,.07+.06*rng.random());t+=.085+.05*rng.random()
for i in range(16):pop(FILL+.1+i*.085)
for x in (BOOT,5.1,6.75,LIST,LIST+.12,LIST+.24):pop(x)
def tone(at,fr,d,g):
    t=tt(d);add(np.sin(2*np.pi*fr*t)*np.exp(-t*7),at,g)
tone(LOW,740,.5,.3);tone(LOW+.14,740,.5,.3)  # low stock alert
tone(MAIL+.15,1175,.8,.22);tone(MAIL+.25,1760,.8,.18)
f=int(.25*SR);o[-f:]*=np.linspace(1,0,f)
o=np.tanh(o*1.1);o=o/np.abs(o).max()*.9
w=wave.open("a.wav","wb");w.setnchannels(1);w.setsampwidth(2);w.setframerate(SR);w.writeframes((o*32767).astype(np.int16).tobytes())
