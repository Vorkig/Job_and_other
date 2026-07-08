import os
import glob

# 1. Укажите путь к вашей директории
directory_path = "D:\востановленно\Gendannet\Поиск"

# 2. Найдите все файлы с расширением .bak в указанной директории
# glob.glob(f"{directory_path}/*.bak") возвращает список путей к файлам
bak_files = glob.glob(os.path.join(directory_path, '*.bak'))

# 3. Пройдите циклом по списку и удалите каждый файл
for file_path in bak_files:
    try:
        os.remove(file_path)
        print(f"Удален файл: {file_path}")
    except OSError as e:
        print(f"Ошибка при удалении {file_path}: {e}")

print("Удаление файлов .bak завершено.")
