import os
from pypdf import PdfReader, PdfReadError # Используем pypdf, если установлен
# from PyPDF2 import PdfReader, PdfReadError # Если используете PyPDF2

def check_and_delete_corrupt_pdfs(folder_path):
    """
    Проверяет PDF файлы в указанной папке на ошибки формата
    и удаляет те, которые не удается прочитать.
    """
    for filename in os.listdir(folder_path):
        if filename.endswith(".pdf"):
            file_path = os.path.join(folder_path, filename)
            print(f"Проверка файла: {filename}")
            try:
                # Попытка открыть и прочитать файл
                reader = PdfReader(file_path)
                # Можно также проверить количество страниц или другие свойства
                # Например, если файл пустой или имеет неверную структуру,
                # 'len(reader.pages)' может вызвать ошибку или вернуть 0.
                if len(reader.pages) == 0:
                    print(f"Файл {filename} пуст или не содержит страниц. Удаление.")
                    os.remove(file_path)
                    print(f"Файл {filename} удален.")
                else:
                    print(f"Файл {filename} корректен ({len(reader.pages)} страниц).")
            except PdfReadError:
                # Ошибка чтения PDF (файл поврежден или не является PDF)
                print(f"Ошибка чтения файла {filename}. Файл поврежден. Удаление.")
                os.remove(file_path)
                print(f"Файл {filename} удален.")
            except Exception as e:
                # Другие непредвиденные ошибки
                print(f"Неизвестная ошибка с файлом {filename}: {e}. Пропуск.")
            print("-" * 20)

# Укажите путь к вашей папке
folder_with_pdfs = "D:\востановленно\Gendannet\Поиск"
# Или для текущей папки: folder_with_pdfs = "."

check_and_delete_corrupt_pdfs(folder_with_pdfs)