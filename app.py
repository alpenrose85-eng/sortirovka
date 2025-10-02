import re
import pandas as pd
from typing import List, Dict, Tuple
import io

def parse_correct_order(file_content: str) -> List[Dict]:
    """
    Парсит правильный порядок образцов из файла с вырезками
    """
    lines = file_content.split('\n')
    correct_samples = []
    
    for line in lines:
        # Ищем строки с номерами и названиями образцов
        match = re.match(r'^\s*(\d+)\s+([^\d].*)$', line.strip())
        if match:
            sample_number = int(match.group(1))
            sample_name = match.group(2).strip()
            
            # Убираем разметку типа [ ]{.mark}
            sample_name = re.sub(r'\[(.*?)\]\{\.mark\}', r'\1', sample_name)
            
            correct_samples.append({
                'order': sample_number,
                'correct_name': sample_name,
                'key': create_sample_key(sample_name)
            })
    
    return correct_samples

def create_sample_key(sample_name: str) -> str:
    """
    Создает ключ для сопоставления образцов из разных источников
    """
    # Нормализуем название
    normalized = re.sub(r'\s+', ' ', sample_name.strip()).lower()
    
    # Извлекаем ключевые компоненты для сопоставления
    patterns = [
        r'([а-я]+)\s*([а-я]+)?\s*\((\d+[-\d]*),\s*([а-я])\)',  # КПП ВД(50,А)
        r'([а-я]+)\s*([а-я]+)?\s*\((\d+)\)',  # Резервные паттерны
        r'(\d+)[,_]\s*([а-я]+)',  # Для формата "28_КПП ВД"
    ]
    
    for pattern in patterns:
        match = re.search(pattern, normalized)
        if match:
            parts = [p for p in match.groups() if p]
            return '_'.join(parts)
    
    # Если паттерн не найден, ищем числа в названии
    numbers = re.findall(r'\d+', normalized)
    if numbers:
        return f"sample_{numbers[-1]}"
    
    return normalized

def parse_chemical_tables(file_content: str) -> Dict[str, List[Dict]]:
    """
    Парсит все таблицы химического анализа из файла
    Возвращает словарь: {марка_стали: [список_образцов]}
    """
    lines = file_content.split('\n')
    tables = {}
    current_steel_grade = None
    current_table = []
    in_table = False
    header_found = False
    
    for line in lines:
        # Ищем начало новой марки стали
        steel_match = re.search(r'Марка стали:\s*([^\n]+)', line)
        if steel_match:
            # Сохраняем предыдущую таблицу, если есть
            if current_steel_grade and current_table:
                tables[current_steel_grade] = current_table
                current_table = []
            
            current_steel_grade = steel_match.group(1).strip()
            in_table = False
            header_found = False
            continue
        
        # Ищем начало таблицы (строка с разделителями)
        if re.match(r'^-+\s+-+', line) and current_steel_grade:
            if not in_table:
                in_table = True
            elif header_found:
                # Конец таблицы
                if current_table:
                    tables[current_steel_grade] = current_table
                    current_table = []
                in_table = False
                header_found = False
            continue
        
        # Парсим строки с данными образцов
        if in_table and current_steel_grade:
            # Пропускаем строку с требованиями ТУ
            if 'Требования ТУ' in line or '14-3Р-55-2001' in line:
                continue
            
            # Ищем строки с образцами (содержат цифры, запятые и названия)
            if re.match(r'^\s*\d+\s+[а-я]', line.lower()):
                parts = re.split(r'\s{2,}', line.strip())
                if len(parts) >= 3:  # Как минимум номер, название и одно измерение
                    sample_data = {
                        'original_name': parts[1],
                        'measurements': parts[2:],  # Все измерения
                        'key': create_sample_key(parts[1])
                    }
                    current_table.append(sample_data)
                    header_found = True
    
    # Добавляем последнюю таблицу
    if current_steel_grade and current_table:
        tables[current_steel_grade] = current_table
    
    return tables

def match_and_sort_samples(original_samples: List[Dict], correct_samples: List[Dict]) -> List[Dict]:
    """
    Сопоставляет и сортирует образцы по правильному порядку
    """
    # Создаем маппинг ключей -> правильные названия и порядок
    key_to_correct = {}
    for correct in correct_samples:
        key_to_correct[correct['key']] = {
            'correct_name': correct['correct_name'],
            'order': correct['order']
        }
    
    # Сопоставляем образцы
    matched_samples = []
    
    for original in original_samples:
        if original['key'] in key_to_correct:
            matched_samples.append({
                'correct_name': key_to_correct[original['key']]['correct_name'],
                'measurements': original['measurements'],
                'order': key_to_correct[original['key']]['order'],
                'original_name': original['original_name'],
                'key': original['key']
            })
    
    # Сортируем по порядку из правильного списка
    matched_samples.sort(key=lambda x: x['order'])
    
    return matched_samples

def create_final_tables(sorted_samples_dict: Dict[str, List[Dict]]) -> Dict[str, pd.DataFrame]:
    """
    Создает финальные таблицы для каждой марки стали
    """
    final_tables = {}
    
    for steel_grade, samples in sorted_samples_dict.items():
        if not samples:
            continue
            
        # Определяем количество столбцов измерений
        num_measurements = len(samples[0]['measurements'])
        columns = ['№', 'Образец'] + [f'Измерение {i+1}' for i in range(num_measurements)]
        
        data = []
        for i, sample in enumerate(samples):
            row = [i+1, sample['correct_name']] + sample['measurements']
            data.append(row)
        
        final_tables[steel_grade] = pd.DataFrame(data, columns=columns)
    
    return final_tables

def process_multiple_files(correct_order_content: str, chemical_analysis_content: str) -> Dict[str, pd.DataFrame]:
    """
    Основная функция для обработки данных из нескольких файлов
    """
    # Парсим правильный порядок
    correct_samples = parse_correct_order(correct_order_content)
    
    # Парсим таблицы химического анализа
    chemical_tables = parse_chemical_tables(chemical_analysis_content)
    
    # Обрабатываем каждую таблицу отдельно
    sorted_samples_dict = {}
    
    for steel_grade, samples in chemical_tables.items():
        sorted_samples = match_and_sort_samples(samples, correct_samples)
        sorted_samples_dict[steel_grade] = sorted_samples
    
    # Создаем финальные таблицы
    final_tables = create_final_tables(sorted_samples_dict)
    
    return final_tables, correct_samples, chemical_tables

def get_matching_stats(correct_samples: List[Dict], chemical_tables: Dict[str, List[Dict]], final_tables: Dict[str, pd.DataFrame]) -> Dict:
    """
    Возвращает статистику по сопоставлению образцов
    """
    total_correct = len(correct_samples)
    
    total_chemical = 0
    for samples in chemical_tables.values():
        total_chemical += len(samples)
    
    total_matched = 0
    for table in final_tables.values():
        total_matched += len(table)
    
    return {
        'total_correct_samples': total_correct,
        'total_chemical_samples': total_chemical,
        'total_matched_samples': total_matched,
        'matching_rate': round((total_matched / total_chemical) * 100, 2) if total_chemical > 0 else 0
    }