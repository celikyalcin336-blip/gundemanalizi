@echo off
chcp 65001 >nul
cd /d "%~dp0"
echo ========================================================
echo  GUNDEM ANALIZI - SOSYAL MEDYA OTOMATIK PAYLASIM BOTU
echo  FB + IG: 09:35, 12:30, 16:30, 18:20, 20:30 (Meta Suite)
echo  TikTok Reels (Muzikli): 22:15 (Telegram'a hazir duser)
echo  Durdurmak icin bu pencereyi kapatabilirsiniz.
echo ========================================================
python pc_social_scheduler.py --daemon
pause
