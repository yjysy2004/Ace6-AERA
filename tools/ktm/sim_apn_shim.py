import struct
from keystone import Ks, KS_ARCH_ARM64, KS_MODE_LITTLE_ENDIAN
CALL, ORIGINAL, GET, CAVE = 0x93bbc0, 0x89d408, 0xc24880, 0xc26820
KEYS = [f'sys.aera.mobile.auto.apn{i}'.encode() for i in range(3)]
# Only the UI call site: x0=state+0xb0, w1=target, x2=state+0xc8.
# state+0xe0 is the current selection. 96 bytes reserved for PROP_VALUE_MAX=92.
ASM = '''
stp x29,x30,[sp,#-176]!
mov x29,sp
stp x0,x1,[sp,#16]
str x2,[sp,#32]
cmp w1,#2
b.hi unchanged
ldrb w9,[x0]
tbnz w9,#0,unchanged
cbz w9,target
ldr w10,[x0,#48]
cmp w10,#2
b.hi unchanged
adr x0,keys
add x0,x0,x10,lsl #5
add x1,sp,#80
bl 0xc24880
cbz w0,unchanged
cmp w0,#22
b.hi unchanged
ldr x9,[sp,#16]
ldrb w10,[x9],#1
cmp w10,w0,lsl #1
b.ne unchanged
add x10,sp,#80
compare:
ldrb w11,[x9],#1
ldrb w12,[x10],#1
cmp w11,w12
b.ne unchanged
subs w0,w0,#1
b.ne compare
target:
ldr w10,[sp,#24]
adr x0,keys
add x0,x0,x10,lsl #5
add x1,sp,#80
bl 0xc24880
cbz w0,unchanged
cmp w0,#22
b.hi unchanged
add x9,sp,#48
stp xzr,xzr,[x9]
str xzr,[x9,#16]
lsl w10,w0,#1
strb w10,[x9],#1
add x10,sp,#80
copy:
ldrb w11,[x10],#1
strb w11,[x9],#1
subs w0,w0,#1
b.ne copy
add x0,sp,#48
ldr w1,[sp,#24]
ldr x2,[sp,#32]
bl 0x89d408
tbz w0,#0,done
ldr x9,[sp,#16]
ldp x10,x11,[sp,#48]
ldr x12,[sp,#64]
stp x10,x11,[x9]
str x12,[x9,#16]
b done
unchanged:
ldp x0,x1,[sp,#16]
ldr x2,[sp,#32]
ldp x29,x30,[sp],#176
b 0x89d408
done:
ldp x29,x30,[sp],#176
ret
keys:
'''
ks=Ks(KS_ARCH_ARM64, KS_MODE_LITTLE_ENDIAN)
def asm(s,a): return bytes(ks.asm(s,addr=a)[0])
CODE=asm(ASM,CAVE)+b''.join(k.ljust(32,b'\0') for k in KEYS)
BRANCH=asm(f'bl {CAVE:#x}',CALL)
def patch(data):
    b=bytearray(data); end=CAVE+len(CODE)
    assert end<=0xc26aa0 and not any(b[CAVE:end])
    assert b[CALL:CALL+4]==asm(f'bl {ORIGINAL:#x}',CALL)
    assert struct.unpack_from('<IIQQ',b,0xe8)==(1,5,0x5b4000,0x5b4000)
    assert struct.unpack_from('<QQ',b,0x108)==(0x672820,)*2
    b[CALL:CALL+4]=BRANCH; b[CAVE:end]=CODE
    struct.pack_into('<QQ',b,0x108,*([end-0x5b4000]*2))
    return bytes(b)
