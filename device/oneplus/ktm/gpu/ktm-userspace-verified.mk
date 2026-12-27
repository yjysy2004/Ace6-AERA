# PLQ110: file presence only; run sha256sum separately before building.
KTM_FILES := lib/modules/msm_kgsl.ko \
    vendor/bin/hw/vendor-oplus-hardware-touch-V2-hbp5-service \
    vendor/bin/hw/vendor.qti.hardware.display.allocator-service \
    vendor/bin/ktm-touchDaemon \
    vendor/firmware/gen80000_aqe.fw \
    vendor/firmware/gen80000_gmu.bin \
    vendor/firmware/gen80000_sqe.fw \
    vendor/firmware/gen80000_zap.mbn \
    vendor/firmware/tp/ktm/GloveDetect.tflite \
    vendor/firmware/tp/ktm/libIfp.so \
    vendor/firmware/tp/ktm/libaifilm.so \
    vendor/firmware/tp/ktm/libpostalgo.so \
    vendor/firmware/tp/ktm/libprealgo.so \
    vendor/firmware/tp/ktm/libs3910.so \
    vendor/firmware/tp/ktm/libsynaHal.so \
    vendor/firmware/tp/ktm/main_synaptics-s3910_tianma_aging_limit.csv \
    vendor/firmware/tp/ktm/main_synaptics-s3910_tianma_limit.csv \
    vendor/firmware/tp/ktm/model.tflite \
    vendor/firmware/tp/ktm/vnd_algo_config_main.xml \
    vendor/firmware/tp/ktm/vnd_custom_config_main.xml \
    vendor/firmware/tp/ktm/vnd_edge_touch_config_main.xml \
    vendor/firmware/tp/ktm/vnd_touch_project_config.xml \
    vendor/firmware/tp/ktm/vnd_touch_scene_config_main.xml \
    vendor/firmware/tp/ktm/vnd_tp_fw_main.bin \
    vendor/lib64/egl/eglSubDriverAndroid.so \
    vendor/lib64/egl/libEGL_adreno.so \
    vendor/lib64/egl/libGLESv2_adreno.so \
    vendor/lib64/egl/libq3dtools_adreno.so \
    vendor/lib64/egl/libq3dtools_esx.so \
    vendor/lib64/ktm-touch/vendor.oplus.hardware.touch-V1-ndk.so \
    vendor/lib64/ktm-touch/vendor.oplus.hardware.touch-V2-ndk.so \
    vendor/lib64/libadreno_utils.so \
    vendor/lib64/libdisplaydebug.so \
    vendor/lib64/libdrmutils.so \
    vendor/lib64/libgralloc.qti.so \
    vendor/lib64/libgralloccore.so \
    vendor/lib64/libgralloctypes.so \
    vendor/lib64/libgrallocutils.so \
    vendor/lib64/libgsl.so \
    vendor/lib64/libllvm-glnext.so \
    vendor/lib64/libllvm-qgl.so \
    vendor/lib64/libmapperutils.so \
    vendor/lib64/libsdmutils.so \
    vendor/lib64/mapper.qti.so \
    vendor/lib64/vendor.qti.hardware.display.config-V7-ndk.so \
    vendor/lib64/vendor.qti.hardware.display.mapper@2.0.so \
    vendor/lib64/vendor.qti.hardware.display.mapper@3.0.so \
    vendor/lib64/vendor.qti.hardware.display.mapper@4.0.so \
    vendor/lib64/vendor.qti.hardware.display.mapperextensions@1.0.so \
    vendor/lib64/vendor.qti.hardware.display.mapperextensions@1.1.so \
    vendor/lib64/vendor.qti.hardware.display.mapperextensions@1.2.so \
    vendor/lib64/vendor.qti.hardware.display.mapperextensions@1.3.so \
    vendor/lib64/vendor.qti.hardware.display.snapalloc-impl.so
KTM_MISSING := $(foreach k,$(KTM_FILES),$(if $(wildcard $(DEVICE_PATH)/recovery/root/$(k)),,$(k)))
ifneq ($(strip $(KTM_MISSING)),)
$(error KTM: missing recovery assets: $(KTM_MISSING))
endif
