@echo off
chcp 65001 >nul
cd /d "%~dp0"
echo ========================================================
echo  GUNDEM ANALIZI - META BUSINESS SUITE GIRIS KURULUMU
echo  Acilan Chrome'da Facebook ve Instagram hesabiniza giris
echo  yapin. Composer ekrani acildiginda pencereyi kapatin.
echo ========================================================
python meta_suite_poster.py --login
pause
