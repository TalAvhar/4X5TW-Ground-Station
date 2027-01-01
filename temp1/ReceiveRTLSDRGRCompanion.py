#!/usr/bin/env python3
# -*- coding: utf-8 -*-

#
# SPDX-License-Identifier: GPL-3.0
#
# GNU Radio Python Flow Graph
# Title: ReceiveRTLSDRGRCompanion
# Author: Tal Avhar
# GNU Radio version: 3.10.1.1

from packaging.version import Version as StrictVersion

if __name__ == '__main__':
    import ctypes
    import sys
    if sys.platform.startswith('linux'):
        try:
            x11 = ctypes.cdll.LoadLibrary('libX11.so')
            x11.XInitThreads()
        except:
            print("Warning: failed to XInitThreads()")

from PyQt5 import Qt
from gnuradio import qtgui
from gnuradio.filter import firdes
import sip
from gnuradio import analog
from gnuradio import blocks
from gnuradio import digital
from gnuradio import filter
from gnuradio import gr
from gnuradio.fft import window
import sys
import signal
from argparse import ArgumentParser
from gnuradio.eng_arg import eng_float, intx
from gnuradio import eng_notation
from gnuradio import gr, pdu
from gnuradio import soapy
from gnuradio import zeromq
import satellites.components.deframers
import satellites.components.demodulators



from gnuradio import qtgui

class ReceiveRTLSDRGRCompanion(gr.top_block, Qt.QWidget):

    def __init__(self):
        gr.top_block.__init__(self, "ReceiveRTLSDRGRCompanion", catch_exceptions=True)
        Qt.QWidget.__init__(self)
        self.setWindowTitle("ReceiveRTLSDRGRCompanion")
        qtgui.util.check_set_qss()
        try:
            self.setWindowIcon(Qt.QIcon.fromTheme('gnuradio-grc'))
        except:
            pass
        self.top_scroll_layout = Qt.QVBoxLayout()
        self.setLayout(self.top_scroll_layout)
        self.top_scroll = Qt.QScrollArea()
        self.top_scroll.setFrameStyle(Qt.QFrame.NoFrame)
        self.top_scroll_layout.addWidget(self.top_scroll)
        self.top_scroll.setWidgetResizable(True)
        self.top_widget = Qt.QWidget()
        self.top_scroll.setWidget(self.top_widget)
        self.top_layout = Qt.QVBoxLayout(self.top_widget)
        self.top_grid_layout = Qt.QGridLayout()
        self.top_layout.addLayout(self.top_grid_layout)

        self.settings = Qt.QSettings("GNU Radio", "ReceiveRTLSDRGRCompanion")

        try:
            if StrictVersion(Qt.qVersion()) < StrictVersion("5.0.0"):
                self.restoreGeometry(self.settings.value("geometry").toByteArray())
            else:
                self.restoreGeometry(self.settings.value("geometry"))
        except:
            pass

        ##################################################
        # Variables
        ##################################################
        self.taps = taps = 1
        self.samp_rate = samp_rate = 1.5e6
        self.modulation = modulation = 2
        self.ismodem = ismodem = 1
        self.gain = gain = 10
        self.fsk_deviation_hz = fsk_deviation_hz = 4800
        self.freq_correction = freq_correction = 0
        self.freq = freq = 436392849
        self.deviation = deviation = 400
        self.decimation_factor = decimation_factor = 10
        self.channel_rate = channel_rate = 0
        self.baud_rate = baud_rate = 9600
        self.bandwidth = bandwidth = 20000
        self.audio_rate = audio_rate = 48000
        self.af_carrier = af_carrier = 1700

        ##################################################
        # Blocks
        ##################################################
        self.zeromq_push_msg_sink_1 = zeromq.push_msg_sink('tcp://*:5555', 100, True)
        self.zeromq_pub_msg_sink_0 = zeromq.pub_msg_sink('tcp://*:5555', 100, True)
        self.soapy_rtlsdr_source_0 = None
        dev = 'driver=rtlsdr'
        stream_args = ''
        tune_args = ['']
        settings = ['']

        self.soapy_rtlsdr_source_0 = soapy.source(dev, "fc32", 1, 'driver=rtlsdr',
                                  stream_args, tune_args, settings)
        self.soapy_rtlsdr_source_0.set_sample_rate(0, samp_rate)
        self.soapy_rtlsdr_source_0.set_gain_mode(0, False)
        self.soapy_rtlsdr_source_0.set_frequency(0, freq)
        self.soapy_rtlsdr_source_0.set_frequency_correction(0, 0)
        self.soapy_rtlsdr_source_0.set_gain(0, 'TUNER', gain)
        self.satellites_fsk_demodulator_0 = satellites.components.demodulators.fsk_demodulator(baudrate = baud_rate, samp_rate = samp_rate, iq = True, subaudio = False, options="")
        self.satellites_bpsk_demodulator_0_0 = satellites.components.demodulators.bpsk_demodulator(baudrate = baud_rate, samp_rate = samp_rate, f_offset = 0, differential = True, manchester = False, iq = True, options="")
        self.satellites_bpsk_demodulator_0 = satellites.components.demodulators.bpsk_demodulator(baudrate = baud_rate, samp_rate = samp_rate, f_offset = 0, differential = True, manchester = False, iq = True, options="")
        self.satellites_ax25_deframer_0 = satellites.components.deframers.ax25_deframer(g3ruh_scrambler=True, options="")
        self.satellites_afsk_demodulator_0 = satellites.components.demodulators.afsk_demodulator(baudrate = baud_rate, samp_rate = samp_rate, iq = False, af_carrier = af_carrier, deviation = deviation, options="")
        self.rational_resampler_xxx_0_0 = filter.rational_resampler_fff(
                interpolation=1,
                decimation=1,
                taps=[],
                fractional_bw=0)
        self.rational_resampler_xxx_0 = filter.rational_resampler_fff(
                interpolation=1,
                decimation=1,
                taps=[],
                fractional_bw=0)
        self.qtgui_sink_x_0 = qtgui.sink_f(
            1024, #fftsize
            window.WIN_BLACKMAN_hARRIS, #wintype
            freq, #fc
            samp_rate, #bw
            "", #name
            True, #plotfreq
            True, #plotwaterfall
            True, #plottime
            True, #plotconst
            None # parent
        )
        self.qtgui_sink_x_0.set_update_time(1.0/10)
        self._qtgui_sink_x_0_win = sip.wrapinstance(self.qtgui_sink_x_0.qwidget(), Qt.QWidget)

        self.qtgui_sink_x_0.enable_rf_freq(False)

        self.top_layout.addWidget(self._qtgui_sink_x_0_win)
        self.pdu_pdu_to_tagged_stream_1 = pdu.pdu_to_tagged_stream(gr.types.complex_t, 'packet_len')
        self.low_pass_filter_1 = filter.fir_filter_ccf(
            1,
            firdes.low_pass(
                1,
                samp_rate,
                15e3,
                10e3,
                window.WIN_HAMMING,
                6.76))
        self.low_pass_filter_0 = filter.fir_filter_fff(
            1,
            firdes.low_pass(
                gain,
                samp_rate,
                200,
                50,
                window.WIN_HAMMING,
                6.76))
        self.hilbert_fc_1_0 = filter.hilbert_fc(4096, window.WIN_HAMMING, 6.76)
        self.hilbert_fc_1 = filter.hilbert_fc(4096, window.WIN_HAMMING, 6.76)
        self.hilbert_fc_0_0 = filter.hilbert_fc(65, window.WIN_HAMMING, 6.76)
        self.hilbert_fc_0 = filter.hilbert_fc(65, window.WIN_HAMMING, 6.76)
        self.freq_xlating_fir_filter_xxx_0 = filter.freq_xlating_fir_filter_ccc(1, [taps], 700, samp_rate)
        self.digital_costas_loop_cc_0 = digital.costas_loop_cc(0.01, 2, False)
        self.digital_clock_recovery_mm_xx_0 = digital.clock_recovery_mm_ff(samp_rate/baud_rate, 0.25, 0.5, 0.175, 0.005)
        self.digital_binary_slicer_fb_0 = digital.binary_slicer_fb()
        self.dc_blocker_xx_0 = filter.dc_blocker_cc(32, True)
        self.blocks_unpacked_to_packed_xx_1 = blocks.unpacked_to_packed_bb(8, gr.GR_MSB_FIRST)
        self.blocks_uchar_to_float_0 = blocks.uchar_to_float()
        self.blocks_selector_2 = blocks.selector(gr.sizeof_gr_complex*1,0,ismodem)
        self.blocks_selector_2.set_enabled(True)
        self.blocks_selector_0_0 = blocks.selector(gr.sizeof_float*1,modulation,0)
        self.blocks_selector_0_0.set_enabled(True)
        self.blocks_selector_0 = blocks.selector(gr.sizeof_gr_complex*1,0,modulation)
        self.blocks_selector_0.set_enabled(True)
        self.blocks_null_sink_4 = blocks.null_sink(gr.sizeof_float*1)
        self.blocks_null_sink_2 = blocks.null_sink(gr.sizeof_gr_complex*1)
        self.blocks_null_sink_1_1_1 = blocks.null_sink(gr.sizeof_float*1)
        self.blocks_null_sink_1_1_0_0 = blocks.null_sink(gr.sizeof_float*1)
        self.blocks_null_sink_1_1_0 = blocks.null_sink(gr.sizeof_float*1)
        self.blocks_null_sink_1_1 = blocks.null_sink(gr.sizeof_float*1)
        self.blocks_null_sink_1 = blocks.null_sink(gr.sizeof_float*1)
        self.blocks_null_sink_0_2 = blocks.null_sink(gr.sizeof_float*1)
        self.blocks_null_sink_0_1 = blocks.null_sink(gr.sizeof_float*1)
        self.blocks_null_sink_0 = blocks.null_sink(gr.sizeof_float*1)
        self.blocks_multiply_xx_2 = blocks.multiply_vff(1)
        self.blocks_multiply_xx_1_0 = blocks.multiply_vff(1)
        self.blocks_multiply_xx_1 = blocks.multiply_vff(1)
        self.blocks_multiply_xx_0 = blocks.multiply_vff(1)
        self.blocks_multiply_const_xx_0_0 = blocks.multiply_const_ff(480, 1)
        self.blocks_multiply_const_xx_0 = blocks.multiply_const_ff(480, 1)
        self.blocks_message_debug_0 = blocks.message_debug(True)
        self.blocks_file_sink_1 = blocks.file_sink(gr.sizeof_gr_complex*1, '/home/gsauser/DrorTal_project2025_GS_pc/UbuntuGRCEmulatorLib/WSLFiles/.Wav FIles/C:\\Users\\User\\Desktop\\DrorTal_project2025_GS_pc\\FileSinkGRC\\ModulationFileSink.bin', True)
        self.blocks_file_sink_1.set_unbuffered(False)
        self.blocks_complex_to_mag_0_0 = blocks.complex_to_mag(1)
        self.blocks_complex_to_mag_0 = blocks.complex_to_mag(1)
        self.blocks_complex_to_float_6 = blocks.complex_to_float(1)
        self.blocks_complex_to_float_4_0 = blocks.complex_to_float(1)
        self.blocks_complex_to_float_4 = blocks.complex_to_float(1)
        self.blocks_complex_to_float_3_0 = blocks.complex_to_float(1)
        self.blocks_complex_to_float_3 = blocks.complex_to_float(1)
        self.blocks_complex_to_float_1_1 = blocks.complex_to_float(1)
        self.blocks_complex_to_float_1 = blocks.complex_to_float(1)
        self.blocks_complex_to_float_0_0 = blocks.complex_to_float(1)
        self.blocks_complex_to_float_0 = blocks.complex_to_float(1)
        self.blocks_add_xx_0 = blocks.add_vff(1)
        self.band_pass_filter_0_1_0 = filter.interp_fir_filter_ccf(
            1,
            firdes.band_pass(
                gain,
                samp_rate,
                400,
                1e3,
                50,
                window.WIN_BLACKMAN,
                6.76))
        self.band_pass_filter_0_0_0 = filter.fir_filter_ccf(
            1,
            firdes.band_pass(
                1,
                samp_rate,
                200,
                4e3,
                20,
                window.WIN_BLACKMAN,
                6.76))
        self.band_pass_filter_0_0 = filter.fir_filter_ccf(
            1,
            firdes.band_pass(
                gain,
                samp_rate,
                200,
                2e3,
                20,
                window.WIN_BLACKMAN,
                6.76))
        self.analog_sig_source_x_1_1 = analog.sig_source_c(samp_rate, analog.GR_COS_WAVE, -800, 1, 0, -1.57)
        self.analog_sig_source_x_1 = analog.sig_source_c(samp_rate, analog.GR_COS_WAVE, -800, 1, 0, 0)
        self.analog_sig_source_x_0_0 = analog.sig_source_f(samp_rate, analog.GR_COS_WAVE, 800, 1, 0, 0)
        self.analog_sig_source_x_0 = analog.sig_source_f(samp_rate, analog.GR_COS_WAVE, -800, 1, 0, 0)
        self.analog_fm_demod_cf_0 = analog.fm_demod_cf(
        	channel_rate=samp_rate,
        	audio_decim=10,
        	deviation=75000,
        	audio_pass=9e3,
        	audio_stop=12e3,
        	gain=1.0,
        	tau=75e-6,
        )
        self.analog_am_demod_cf_0 = analog.am_demod_cf(
        	channel_rate=samp_rate,
        	audio_decim=int(float(samp_rate)/float(audio_rate)),
        	audio_pass=10e3,
        	audio_stop=12e3,
        )
        self.analog_agc2_xx_0 = analog.agc2_ff(1e-1, 1e-2, 1.0, gain)
        self.analog_agc2_xx_0.set_max_gain(1e3)


        ##################################################
        # Connections
        ##################################################
        self.msg_connect((self.satellites_ax25_deframer_0, 'out'), (self.blocks_message_debug_0, 'print'))
        self.msg_connect((self.satellites_ax25_deframer_0, 'out'), (self.blocks_message_debug_0, 'print_pdu'))
        self.msg_connect((self.satellites_ax25_deframer_0, 'out'), (self.blocks_message_debug_0, 'store'))
        self.msg_connect((self.satellites_ax25_deframer_0, 'out'), (self.pdu_pdu_to_tagged_stream_1, 'pdus'))
        self.msg_connect((self.satellites_ax25_deframer_0, 'out'), (self.zeromq_pub_msg_sink_0, 'in'))
        self.msg_connect((self.satellites_ax25_deframer_0, 'out'), (self.zeromq_push_msg_sink_1, 'in'))
        self.connect((self.analog_agc2_xx_0, 0), (self.qtgui_sink_x_0, 0))
        self.connect((self.analog_am_demod_cf_0, 0), (self.blocks_selector_0_0, 0))
        self.connect((self.analog_fm_demod_cf_0, 0), (self.blocks_selector_0_0, 1))
        self.connect((self.analog_sig_source_x_0, 0), (self.blocks_multiply_xx_1, 1))
        self.connect((self.analog_sig_source_x_0_0, 0), (self.blocks_multiply_xx_1_0, 1))
        self.connect((self.analog_sig_source_x_1, 0), (self.blocks_complex_to_float_1, 0))
        self.connect((self.analog_sig_source_x_1_1, 0), (self.blocks_complex_to_float_1_1, 0))
        self.connect((self.band_pass_filter_0_0, 0), (self.blocks_complex_to_float_4, 0))
        self.connect((self.band_pass_filter_0_0_0, 0), (self.blocks_complex_to_float_4_0, 0))
        self.connect((self.band_pass_filter_0_1_0, 0), (self.blocks_complex_to_mag_0, 0))
        self.connect((self.blocks_add_xx_0, 0), (self.blocks_selector_0_0, 3))
        self.connect((self.blocks_complex_to_float_0, 1), (self.blocks_multiply_xx_0, 0))
        self.connect((self.blocks_complex_to_float_0, 0), (self.blocks_null_sink_1, 0))
        self.connect((self.blocks_complex_to_float_0_0, 0), (self.blocks_multiply_xx_2, 0))
        self.connect((self.blocks_complex_to_float_0_0, 1), (self.blocks_null_sink_0, 0))
        self.connect((self.blocks_complex_to_float_1, 0), (self.blocks_multiply_xx_0, 1))
        self.connect((self.blocks_complex_to_float_1, 1), (self.blocks_null_sink_0_1, 0))
        self.connect((self.blocks_complex_to_float_1_1, 0), (self.blocks_multiply_xx_2, 1))
        self.connect((self.blocks_complex_to_float_1_1, 1), (self.blocks_null_sink_0_2, 0))
        self.connect((self.blocks_complex_to_float_3, 1), (self.blocks_null_sink_1_1, 0))
        self.connect((self.blocks_complex_to_float_3, 0), (self.rational_resampler_xxx_0, 0))
        self.connect((self.blocks_complex_to_float_3_0, 1), (self.blocks_null_sink_1_1_1, 0))
        self.connect((self.blocks_complex_to_float_3_0, 0), (self.rational_resampler_xxx_0_0, 0))
        self.connect((self.blocks_complex_to_float_4, 1), (self.blocks_null_sink_1_1_0, 0))
        self.connect((self.blocks_complex_to_float_4, 0), (self.hilbert_fc_1, 0))
        self.connect((self.blocks_complex_to_float_4_0, 1), (self.blocks_null_sink_1_1_0_0, 0))
        self.connect((self.blocks_complex_to_float_4_0, 0), (self.hilbert_fc_1_0, 0))
        self.connect((self.blocks_complex_to_float_6, 1), (self.blocks_null_sink_4, 0))
        self.connect((self.blocks_complex_to_float_6, 0), (self.satellites_afsk_demodulator_0, 0))
        self.connect((self.blocks_complex_to_mag_0, 0), (self.low_pass_filter_0, 0))
        self.connect((self.blocks_complex_to_mag_0_0, 0), (self.hilbert_fc_0, 0))
        self.connect((self.blocks_complex_to_mag_0_0, 0), (self.hilbert_fc_0_0, 0))
        self.connect((self.blocks_multiply_const_xx_0, 0), (self.blocks_selector_0_0, 2))
        self.connect((self.blocks_multiply_const_xx_0_0, 0), (self.blocks_selector_0_0, 4))
        self.connect((self.blocks_multiply_xx_0, 0), (self.blocks_add_xx_0, 0))
        self.connect((self.blocks_multiply_xx_1, 0), (self.blocks_multiply_const_xx_0, 0))
        self.connect((self.blocks_multiply_xx_1_0, 0), (self.blocks_multiply_const_xx_0_0, 0))
        self.connect((self.blocks_multiply_xx_2, 0), (self.blocks_add_xx_0, 1))
        self.connect((self.blocks_selector_0, 0), (self.analog_am_demod_cf_0, 0))
        self.connect((self.blocks_selector_0, 1), (self.analog_fm_demod_cf_0, 0))
        self.connect((self.blocks_selector_0, 4), (self.band_pass_filter_0_0_0, 0))
        self.connect((self.blocks_selector_0, 6), (self.blocks_complex_to_float_6, 0))
        self.connect((self.blocks_selector_0, 3), (self.blocks_complex_to_mag_0_0, 0))
        self.connect((self.blocks_selector_0, 2), (self.dc_blocker_xx_0, 0))
        self.connect((self.blocks_selector_0, 8), (self.freq_xlating_fir_filter_xxx_0, 0))
        self.connect((self.blocks_selector_0, 7), (self.satellites_bpsk_demodulator_0, 0))
        self.connect((self.blocks_selector_0, 5), (self.satellites_fsk_demodulator_0, 0))
        self.connect((self.blocks_selector_0_0, 0), (self.analog_agc2_xx_0, 0))
        self.connect((self.blocks_selector_2, 0), (self.blocks_null_sink_2, 0))
        self.connect((self.blocks_selector_2, 1), (self.digital_costas_loop_cc_0, 0))
        self.connect((self.blocks_uchar_to_float_0, 0), (self.satellites_ax25_deframer_0, 0))
        self.connect((self.blocks_unpacked_to_packed_xx_1, 0), (self.blocks_uchar_to_float_0, 0))
        self.connect((self.dc_blocker_xx_0, 0), (self.band_pass_filter_0_0, 0))
        self.connect((self.digital_binary_slicer_fb_0, 0), (self.blocks_unpacked_to_packed_xx_1, 0))
        self.connect((self.digital_clock_recovery_mm_xx_0, 0), (self.digital_binary_slicer_fb_0, 0))
        self.connect((self.digital_costas_loop_cc_0, 0), (self.low_pass_filter_1, 0))
        self.connect((self.freq_xlating_fir_filter_xxx_0, 0), (self.band_pass_filter_0_1_0, 0))
        self.connect((self.hilbert_fc_0, 0), (self.blocks_complex_to_float_0, 0))
        self.connect((self.hilbert_fc_0_0, 0), (self.blocks_complex_to_float_0_0, 0))
        self.connect((self.hilbert_fc_1, 0), (self.blocks_complex_to_float_3, 0))
        self.connect((self.hilbert_fc_1_0, 0), (self.blocks_complex_to_float_3_0, 0))
        self.connect((self.low_pass_filter_0, 0), (self.blocks_selector_0_0, 8))
        self.connect((self.low_pass_filter_1, 0), (self.satellites_bpsk_demodulator_0_0, 0))
        self.connect((self.pdu_pdu_to_tagged_stream_1, 0), (self.blocks_file_sink_1, 0))
        self.connect((self.rational_resampler_xxx_0, 0), (self.blocks_multiply_xx_1, 0))
        self.connect((self.rational_resampler_xxx_0_0, 0), (self.blocks_multiply_xx_1_0, 0))
        self.connect((self.satellites_afsk_demodulator_0, 0), (self.blocks_selector_0_0, 6))
        self.connect((self.satellites_bpsk_demodulator_0, 0), (self.blocks_selector_0_0, 7))
        self.connect((self.satellites_bpsk_demodulator_0_0, 0), (self.digital_clock_recovery_mm_xx_0, 0))
        self.connect((self.satellites_fsk_demodulator_0, 0), (self.blocks_selector_0_0, 5))
        self.connect((self.soapy_rtlsdr_source_0, 0), (self.blocks_selector_0, 0))
        self.connect((self.soapy_rtlsdr_source_0, 0), (self.blocks_selector_2, 0))


    def closeEvent(self, event):
        self.settings = Qt.QSettings("GNU Radio", "ReceiveRTLSDRGRCompanion")
        self.settings.setValue("geometry", self.saveGeometry())
        self.stop()
        self.wait()

        event.accept()

    def get_taps(self):
        return self.taps

    def set_taps(self, taps):
        self.taps = taps
        self.freq_xlating_fir_filter_xxx_0.set_taps([self.taps])

    def get_samp_rate(self):
        return self.samp_rate

    def set_samp_rate(self, samp_rate):
        self.samp_rate = samp_rate
        self.analog_sig_source_x_0.set_sampling_freq(self.samp_rate)
        self.analog_sig_source_x_0_0.set_sampling_freq(self.samp_rate)
        self.analog_sig_source_x_1.set_sampling_freq(self.samp_rate)
        self.analog_sig_source_x_1_1.set_sampling_freq(self.samp_rate)
        self.band_pass_filter_0_0.set_taps(firdes.band_pass(self.gain, self.samp_rate, 200, 2e3, 20, window.WIN_BLACKMAN, 6.76))
        self.band_pass_filter_0_0_0.set_taps(firdes.band_pass(1, self.samp_rate, 200, 4e3, 20, window.WIN_BLACKMAN, 6.76))
        self.band_pass_filter_0_1_0.set_taps(firdes.band_pass(self.gain, self.samp_rate, 400, 1e3, 50, window.WIN_BLACKMAN, 6.76))
        self.digital_clock_recovery_mm_xx_0.set_omega(self.samp_rate/self.baud_rate)
        self.low_pass_filter_0.set_taps(firdes.low_pass(self.gain, self.samp_rate, 200, 50, window.WIN_HAMMING, 6.76))
        self.low_pass_filter_1.set_taps(firdes.low_pass(1, self.samp_rate, 15e3, 10e3, window.WIN_HAMMING, 6.76))
        self.qtgui_sink_x_0.set_frequency_range(self.freq, self.samp_rate)
        self.soapy_rtlsdr_source_0.set_sample_rate(0, self.samp_rate)

    def get_modulation(self):
        return self.modulation

    def set_modulation(self, modulation):
        self.modulation = modulation
        self.blocks_selector_0.set_output_index(self.modulation)
        self.blocks_selector_0_0.set_input_index(self.modulation)

    def get_ismodem(self):
        return self.ismodem

    def set_ismodem(self, ismodem):
        self.ismodem = ismodem
        self.blocks_selector_2.set_output_index(self.ismodem)

    def get_gain(self):
        return self.gain

    def set_gain(self, gain):
        self.gain = gain
        self.analog_agc2_xx_0.set_gain(self.gain)
        self.band_pass_filter_0_0.set_taps(firdes.band_pass(self.gain, self.samp_rate, 200, 2e3, 20, window.WIN_BLACKMAN, 6.76))
        self.band_pass_filter_0_1_0.set_taps(firdes.band_pass(self.gain, self.samp_rate, 400, 1e3, 50, window.WIN_BLACKMAN, 6.76))
        self.low_pass_filter_0.set_taps(firdes.low_pass(self.gain, self.samp_rate, 200, 50, window.WIN_HAMMING, 6.76))
        self.soapy_rtlsdr_source_0.set_gain(0, 'TUNER', self.gain)

    def get_fsk_deviation_hz(self):
        return self.fsk_deviation_hz

    def set_fsk_deviation_hz(self, fsk_deviation_hz):
        self.fsk_deviation_hz = fsk_deviation_hz

    def get_freq_correction(self):
        return self.freq_correction

    def set_freq_correction(self, freq_correction):
        self.freq_correction = freq_correction

    def get_freq(self):
        return self.freq

    def set_freq(self, freq):
        self.freq = freq
        self.qtgui_sink_x_0.set_frequency_range(self.freq, self.samp_rate)
        self.soapy_rtlsdr_source_0.set_frequency(0, self.freq)

    def get_deviation(self):
        return self.deviation

    def set_deviation(self, deviation):
        self.deviation = deviation

    def get_decimation_factor(self):
        return self.decimation_factor

    def set_decimation_factor(self, decimation_factor):
        self.decimation_factor = decimation_factor

    def get_channel_rate(self):
        return self.channel_rate

    def set_channel_rate(self, channel_rate):
        self.channel_rate = channel_rate

    def get_baud_rate(self):
        return self.baud_rate

    def set_baud_rate(self, baud_rate):
        self.baud_rate = baud_rate
        self.digital_clock_recovery_mm_xx_0.set_omega(self.samp_rate/self.baud_rate)

    def get_bandwidth(self):
        return self.bandwidth

    def set_bandwidth(self, bandwidth):
        self.bandwidth = bandwidth

    def get_audio_rate(self):
        return self.audio_rate

    def set_audio_rate(self, audio_rate):
        self.audio_rate = audio_rate

    def get_af_carrier(self):
        return self.af_carrier

    def set_af_carrier(self, af_carrier):
        self.af_carrier = af_carrier




def main(top_block_cls=ReceiveRTLSDRGRCompanion, options=None):

    if StrictVersion("4.5.0") <= StrictVersion(Qt.qVersion()) < StrictVersion("5.0.0"):
        style = gr.prefs().get_string('qtgui', 'style', 'raster')
        Qt.QApplication.setGraphicsSystem(style)
    qapp = Qt.QApplication(sys.argv)

    tb = top_block_cls()

    tb.start()

    tb.show()

    def sig_handler(sig=None, frame=None):
        tb.stop()
        tb.wait()

        Qt.QApplication.quit()

    signal.signal(signal.SIGINT, sig_handler)
    signal.signal(signal.SIGTERM, sig_handler)

    timer = Qt.QTimer()
    timer.start(500)
    timer.timeout.connect(lambda: None)

    qapp.exec_()

if __name__ == '__main__':
    main()
