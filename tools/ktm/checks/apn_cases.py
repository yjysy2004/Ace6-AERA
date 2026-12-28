import sqlite3,subprocess,sys
from pathlib import Path
exe=Path(sys.argv[1]).resolve()
u=(7,-1,'460','01','中国联通','SIM 1 ');t=(9,-1,'460','11','中国电信','SIM 2')
for i,(rows,default,expected) in enumerate([
 ([u,t],7,['3gnet','3gnet','ctnet']),([t,u],9,['ctnet','3gnet','ctnet']),
 ([u,t,(10,0,'460','00','China Mobile','')],10,['cmnet','cmnet','ctnet']),
 ([(4,1,'460','15','','')],4,['cbnet','','cbnet']),
 ([(5,0,'999','99','','')],5,['custom','custom','']),
 ([(1,0,'460','06','',''),(2,1,'460','03','','')],2,['ctnet','3gnet','ctnet']),
 ([],0,['','','']),([(4,-1,'460','01','','unknown')],4,['','',''])]):
    d=Path('case'+str(i));d.mkdir();db=d/'telephony.db';con=sqlite3.connect(db)
    con.execute('CREATE TABLE siminfo(_id,sim_id,mcc,mnc,carrier_name,display_name)')
    con.executemany('INSERT INTO siminfo VALUES(?,?,?,?,?,?)',rows);con.commit();con.close()
    (d/'settings.xml').write_text(f'<settings><setting name="multi_sim_data_call" value="{default}"/></settings>')
    (d/'preferred.xml').write_text('<string name="apn5"> custom </string>')
    before=db.read_bytes();result=subprocess.check_output([exe],cwd=d,text=True,timeout=5)
    assert result==''.join(f'apn{j}={v}\n' for j,v in enumerate(expected)),(i,result)
    assert db.read_bytes()==before
assert subprocess.run([exe],capture_output=True,timeout=5).returncode!=0
