@echo off
chcp 65001 >nul
REM ==================================================================
REM  build_exe.bat - Gera o executavel Schulz_Calibracao.exe (Windows)
REM  Projeto Aplicado I - Schulz S.A. - AV 04
REM  Pre-requisito: Python 3.10+ instalado (marcar "Add Python to PATH")
REM  Uso: clique duas vezes neste arquivo, ou rode no terminal do VS Code
REM  Os --exclude-module tiram bibliotecas que o programa nao usa
REM  (o .exe cai de ~24 MB para ~16 MB, abaixo do limite de 20 MB do AVA)
REM ==================================================================
cd /d "%~dp0"
echo [1/5] Criando ambiente virtual...
python -m venv .venv || goto :erro
call .venv\Scripts\activate.bat

echo [2/5] Instalando dependencias...
python -m pip install --upgrade pip >nul
pip install -r requirements.txt || goto :erro

echo [3/5] Rodando os testes automatizados...
python -m unittest discover -s tests -v || goto :erro

echo [4/5] Compilando com PyInstaller...
pyinstaller --noconfirm --clean --onefile --windowed ^
  --name Schulz_Calibracao ^
  --paths . ^
  --hidden-import 04_classes ^
  --add-data "04_classes.py;." ^
  --add-data "exemplos;exemplos" ^
  --exclude-module unittest --exclude-module pydoc --exclude-module pydoc_data ^
  --exclude-module asyncio --exclude-module multiprocessing --exclude-module lib2to3 ^
  --exclude-module ssl --exclude-module _ssl --exclude-module _hashlib ^
  --exclude-module charset_normalizer ^
  --exclude-module _codecs_cn --exclude-module _codecs_jp --exclude-module _codecs_kr ^
  --exclude-module _codecs_tw --exclude-module _codecs_hk --exclude-module _codecs_iso2022 ^
  --exclude-module PIL._avif --exclude-module PIL.AvifImagePlugin ^
  --exclude-module PIL._webp --exclude-module PIL.WebPImagePlugin ^
  --exclude-module PIL._imagingcms --exclude-module PIL.ImageCms ^
  --exclude-module PIL._imagingft --exclude-module PIL.ImageFont ^
  --exclude-module PIL._imagingtk --exclude-module PIL.ImageTk ^
  --exclude-module PIL._imagingmath --exclude-module PIL.ImageMath --exclude-module PIL.ImageQt ^
  07_gerador_certificado.py || goto :erro

echo [5/5] Montando a pasta entrega_exe e testando o executavel...
if exist entrega_exe rmdir /s /q entrega_exe
mkdir entrega_exe
copy dist\Schulz_Calibracao.exe entrega_exe\ >nul
xcopy exemplos entrega_exe\exemplos\ /e /i /q >nul
cd entrega_exe
Schulz_Calibracao.exe --cli demo
cd ..

echo.
echo ================================================================
echo  OK! Executavel: entrega_exe\Schulz_Calibracao.exe
echo  Certificados de teste: entrega_exe\certificados\
echo ================================================================
pause
exit /b 0

:erro
echo.
echo *** ERRO no build. Veja a mensagem acima. ***
pause
exit /b 1
