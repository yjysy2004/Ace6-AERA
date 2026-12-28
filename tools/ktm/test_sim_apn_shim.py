from sim_apn_shim import *
from unicorn import Uc, UC_ARCH_ARM64, UC_MODE_ARM, UC_HOOK_CODE
from unicorn.arm64_const import *
from random import Random

def short(s):return (bytes([2*len(s)])+s).ljust(24,b'\0')
def run(base,old,target,value,props,expected,ok=1):
    u=Uc(UC_ARCH_ARM64,UC_MODE_ARM); write=u.mem_write; read=u.mem_read
    r=u.reg_read; w=u.reg_write; X=UC_ARM64_REG_X0
    for a in {CALL&~4095,CAVE&~4095,ORIGINAL&~4095,GET&~4095}:u.mem_map(base+a,4096)
    write(base+CALL,BRANCH);write(base+CAVE,CODE)
    state=0x200000;sp=0x302000;u.mem_map(state,4096);u.mem_map(sp-4096,4096)
    initial=short(value) if value is not None else b'\x21'+bytes(23)
    write(state,initial+b'Z'*24+struct.pack('<I',old)); before=bytes(read(state,52))
    w(X,state);w(X+1,target);w(X+2,state+24);w(UC_ARM64_REG_SP,sp);w(UC_ARM64_REG_FP,888)
    calls=[]
    def stub(u,a,size,ctx):
        if a-base not in (GET,ORIGINAL):return
        assert r(UC_ARM64_REG_SP)%16==0
        if a-base==GET:
            key=bytes(read(r(X),32)).split(b'\0')[0];v=props[KEYS.index(key)]
            assert r(X+1)==sp-96;write(r(X+1),v+b'\0');result=len(v)
        else:
            assert r(X+1)==target and r(X+2)==state+24
            assert bytes(read(state,52))==before
            calls.append(bytes(read(r(X),24)));result=ok
        for i in range(18):w(X+i,0xdeadbeef)
        w(X,result);w(UC_ARM64_REG_PC,r(UC_ARM64_REG_LR))
    u.hook_add(UC_HOOK_CODE,stub);u.emu_start(base+CALL,base+CALL+4,count=600)
    assert calls==[short(expected) if expected is not None else initial],calls
    assert r(X)==ok and r(UC_ARM64_REG_SP)==sp and r(UC_ARM64_REG_FP)==888
    assert bytes(read(state,52))==(calls[0] if ok else initial)+before[24:]
    assert r(UC_ARM64_REG_PC)==base+CALL+4
if __name__=='__main__':
    rng=Random(5);a,b,c=b'auto',b'uninet',b'ctnet';p=[a,b,c]
    cases=[(1,2,b,p,c),(2,1,c,p,b),(0,2,a,p,c),(2,0,c,p,a),(1,2,b'',p,c),
           (1,2,b'manual',p,b'manual'),(1,2,None,p,None),(1,2,b,[a,b,b''],b),
           (1,2,b,[a,b,b'x'*91],b),(1,2,b,[a,b,b'x'*22],b'x'*22),(1,2,b,p,c,0),
           (1,3,b,p,b),(3,2,b,p,b),(1,2,b,[a,b'',c],b),(1,2,b'unineX',p,b'unineX')]
    for i in range(16):
        base=rng.randrange(0x5000000,0x7ffffff)<<12
        for case in cases:run(base,*case)
    print(len(cases)*16,'passed; code and strings:',len(CODE))
