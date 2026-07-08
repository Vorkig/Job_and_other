import os
import glob
from pypdf import PdfReader # Или from PyPDF2 import PdfReader, зависит от версии
from pypdf.errors import PdfReadError # Или from PyPDF2.errors import PdfReadError

# 1. Определите путь к папке
folder_path = "I:\востановленно\pdf\Gendannet\Поиск" # Замените на путь к вашей папке

# 2. Создайте папку, если её нет (для примера)
if not os.path.exists(folder_path):
    os.makedirs(folder_path)
    print(f"Папка {folder_path} создана для примера.")

# 3. Проверка и удаление битых PDF
print(f"Начинаем проверку файлов в: {folder_path}")
for filename in glob.glob(os.path.join(folder_path, '*.pdf')):
    print(f"Проверяем файл: {filename}")
    try:
        # Пытаемся открыть файл с помощью PyPDF2/pypdf
        reader = PdfReader(filename)
        # Можно добавить проверку на количество страниц, если нужно (например, пустой файл)
        if len(reader.pages) == 0:
            print(f"Файл {filename} пуст или не содержит страниц, удаляем.")
            os.remove(filename) # Удаляем пустой файл
        else:
            # Если открылся и есть страницы, считаем его корректным
            print(f"Файл {filename} корректен (найдено {len(reader.pages)} страниц).")
    except PdfReadError as e:
        # Если возникает ошибка чтения, файл считается битым
        print(f"Ошибка чтения файла {filename}: {e}. Удаляем файл.")
        os.remove(filename) # Удаляем битый файл
    except Exception as e:
        # Обработка других возможных ошибок
        print(f"Неизвестная ошибка с файлом {filename}: {e}. Пропускаем.")

print("Проверка завершена.")

