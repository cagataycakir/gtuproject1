#!/bin/bash

stty -echo
printf "Password: "
read PASSWORD
stty echo
printf "\n"

tfoln="temp_sq";

echo $PASSWORD | sudo -S mkdir "$tfoln"
echo $PASSWORD | sudo -S chmod -R 777 "$tfoln"
echo $PASSWORD | sudo -S mount -t tmpfs -o size=2G tmpfs "$tfoln"
ln -s "$(pwd)/djangoapp" "$tfoln/djangoapp"
cd "$tfoln"
mkdir temp_c
export TMPDIR="$(realpath temp_c)"
python3 -m venv .
source ./bin/activate
pip install --no-cache-dir djangorestframework django-import_export djangorestframework Pillow
cd djangoapp
python manage.py runserver 0.0.0.0:8000
deactivate
cd ..
cd ..
read -p "Ram env will be purged. If you want to save any files, copy them out of the folder now. Close any open files and press enter when you are done."
echo $PASSWORD | sudo -S umount "$tfoln"
echo $PASSWORD | sudo -S rmdir "$tfoln"
