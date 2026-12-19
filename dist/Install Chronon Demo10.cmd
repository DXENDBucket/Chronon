@echo off
setlocal
set "JAVA=java.exe"
if exist "%JAVA_HOME%\bin\java.exe" set "JAVA=%JAVA_HOME%\bin\java.exe"
if exist "%ProgramFiles%\Java\jdk-21\bin\java.exe" set "JAVA=%ProgramFiles%\Java\jdk-21\bin\java.exe"
if exist "%JDK21%\bin\java.exe" set "JAVA=%JDK21%\bin\java.exe"
"%JAVA%" -jar "%~dp0chronon-installer-1.21.1-demo10.jar"
if errorlevel 1 (
  echo This installer needs the desktop edition of Java 21 or newer.
  pause
  exit /b 1
)
