import_device ph1_100p.db -package PH1P100SBG484 -speed 3
open_project -single_run ./soc.al
elaborate -top soc_top
read_adc ../constraints/board.adc
read_sdc ../constraints/timing.sdc
optimize_rtl
optimize_gate
legalize_phy_inst
place
route
update_timing -mode final
report_timing_summary -file timing.rpt
bitgen -bit ./soc.bit
close_project
exit
