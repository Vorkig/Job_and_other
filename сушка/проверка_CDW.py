import os
import shutil

def check_and_remove_corrupt_cdw(folder_path):
    """
    Проверяет файлы с расширением .cdw в указанной папке
    на ошибки формата при чтении и удаляет поврежденные файлы.
    """
    print(f"Начинаем проверку в папке: {folder_path}")
    removed_count = 0
    
    for filename in os.listdir(folder_path):
        if filename.endswith(".cdw"):
            file_path = os.path.join(folder_path, filename)
            print(f"Проверяем файл: {filename}")
            
            # Пытаемся открыть и прочитать файл
            try:
                # Чтение в бинарном режиме 'rb' для CDW, если это необходимо
                # Если файл большой, можно читать по частям или только заголовок
                with open(file_path, 'rb') as f:
                    # Читаем первые несколько байтов, чтобы проверить хотя бы целостность файла
                    # Можно прочитать весь файл, но это может быть долго
                    content_head = f.read(1024) # Читаем 1KB
                    # Здесь можно добавить более специфичные проверки формата, 
                    # если известна его структура (например, Magic Number)
                    
                    # Если все прошло гладко, считаем файл "хорошим"
                    print(f"Файл {filename} прочитан успешно (возможно, корректен).")
                    
            except OSError as e:
                # Ошибки ввода-вывода (например, нет прав, диск недоступен)
                print(f"Произошла ошибка ввода-вывода при чтении {filename}: {e}")
                os.remove(file_path)

            except Exception as e:
                # Любые другие ошибки при чтении (потенциально ошибки формата)
                print(f"Обнаружена ошибка формата в файле {filename}: {e}")
                try:
                    os.remove(file_path)
                    print(f"Файл {filename} удален из-за ошибки формата.")
                    removed_count += 1
                except Exception as remove_error:
                    print(f"Не удалось удалить файл {filename}: {remove_error}")
                    
    print(f"Проверка завершена. Удалено {removed_count} файлов.")


folder_to_check = "D:\востановленно\Gendannet\Поиск"
check_and_remove_corrupt_cdw(folder_to_check)
