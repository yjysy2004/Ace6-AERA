from pathlib import Path
import concurrent.futures as cf,subprocess as sp,sys,os,tempfile
root=Path.cwd(); ui=root/'aera-core/aeraui'; tests=ui/'tests'; mobile=root/'device/oneplus/ktm/mobile_data/tests'; here=Path(__file__).resolve().parent
jobs={}
def add(name,*args):jobs[name]=list(map(str,args))
for n in '''wifi_network wifi_dhcp wifi_ip_config public_ip home_layout hardware_keys operation_affinity aera_log_history edge_swipe plugin_download splash_layout root_module_assets display_transform plugin_clipboard plugin_descriptor backup_cancel kernel_kmi image_targets temperature_reader shared_storage plugin_text_input telegram_session_storage font_staging app_vault_progress custom_font_storage'''.split():add(n,tests/(n+'_test.cpp'))
for n,extra in {
 'flash_log':'../aera_flash_log.cpp','kernel_settings':'features/developer/kernel_settings.cpp',
 'file_manager':'features/files/file_manager.cpp','pc_storage':'../aera_remote/pc_storage.cpp',
 'smb_browser':'features/nas/smb_browser.cpp','plugin_activity':'features/plugin_api/activity.cpp',
 'plugin_api_session':'features/plugin_api/session.cpp','fontsource':'features/fonts/fontsource.cpp',
 'font_library':'features/fonts/font_library.cpp','lock_security':'features/security/lock_security.cpp',
 'android_packages_xml':'features/backup/android_packages_xml.cpp',
 'app_registration':'features/backup/android_packages_xml.cpp features/backup/app_registration.cpp',
 'unencrypted_users':'platform/unencrypted_users.cpp features/backup/android_packages_xml.cpp',
 'console_command':'features/plugins/console_commands.cpp'}.items():add(n,tests/(n+'_test.cpp'),*(ui/k for k in extra.split()))
jobs['plugin_download']+=['-Wl,--wrap=execv']
jobs['smb_browser']+=['-Wl,--wrap=posix_spawn'];jobs['pc_storage']+=['-DAERA_PC_HOST_TEST=1']
for n in ['sim','modem_features','oem_miscinfo']:add(n,mobile/(n+'_test.cpp'))
for flag in ['0','1']:
    add('mobile_'+flag,tests/'mobile_data_flag_test.cpp','-DAERA_ENABLE_MOBILE_DATA='+flag,'-DEXPECT_MOBILE_DATA='+flag)
    add('root_'+flag,tests/'root_manager_flag_test.cpp','-DAERA_ENABLE_ROOT_MANAGER='+flag,'-DEXPECT_ROOT_ENABLED='+flag)
add('touch',tests/'touch_input_test.cpp','-DBUILD_TWRPTAR_MAIN','-DTW_NO_HAPTICS')
add('operator',here/'operator.cpp');add('apn',root/'device/oneplus/ktm/mobile_data/aera_mobile_apn.c')
for n in ['partition_preservation','boot_slot_capability','framebuffer_ownership','adb_shutdown','chinese_catalog']:add(n,tests/(n+'_test.py'))
incs=['-I'+str(ui/k) for k in ['.','include','features','features/files','core','components','..','../minuitwrp/include','../twrpinstall/include']]
def run(n):
    log=[]
    def cmd(args,wd):
        p=sp.run(args,cwd=wd,stdout=sp.PIPE,stderr=sp.STDOUT,text=True,timeout=100)
        log.append(p.stdout);p.check_returncode()
    try:
        with tempfile.TemporaryDirectory() as d:
            exe=d+'/test';a=jobs[n]
            if n=='apn':
                cmd(['gcc',*a,'-DAERA_TELEPHONY_DB="telephony.db"','-DAERA_SQLITE_LIB="libsqlite3.so.0"','-DAERA_SETTINGS_XML="settings.xml"','-DAERA_PREFERRED_XML="preferred.xml"','-ldl','-o',exe],d)
                cmd([sys.executable,here/'apn_cases.py',exe],d)
            elif a[0].endswith('.py'):cmd([sys.executable,'-B',*a],tests)
            else:
                cmd(['g++','-std=c++17','-UNDEBUG','-pthread','-I/usr/include/jsoncpp',*incs,*a,'-ljsoncpp','-ltinyxml2','-lcrypto','-lresolv','-lz','-o',exe],d)
                cmd([exe],d)
                if n=='touch':
                    for mode in ['single','legacy']:cmd([exe,mode],d)
        return 'WARN' if 'WARN:' in ''.join(log) else 'PASS',''.join(log)
    except Exception as e:return 'FAIL',''.join(log)+'\n'+str(e)
with cf.ThreadPoolExecutor(max_workers=3) as pool:
    results=dict(zip(jobs,pool.map(run,jobs)))
failed=[]
with open('host.md','w') as report:
    print('## 主机逻辑测试（不是实机）\n\nAPN 助手、provider、脚本来自仓库源码；recovery 主程序来自固定 R5e 底包加单一 shim。\n',file=report)
    for n,(status,log) in results.items():
        print(status,n,flush=True);print('-',status,n,file=report)
        if status!='PASS':print(log[-2200:]);print('```\n'+(log[-40000:] if n=='chinese_catalog' else log[:900])+'\n```',file=report)
        if status=='FAIL':failed.append(n)
    print(f'\n总计 {len(results)} 组，失败 {len(failed)}，警告 {sum(x[0]=="WARN" for x in results.values())}。',file=report)
if failed:sys.exit('Failed: '+', '.join(failed))
