import streamlit as st
import pandas as pd
from utils.processing import process_multiple_files, get_matching_stats
import io
import base64

# Настройка страницы
st.set_page_config(
    page_title="Сортировка химического анализа",
    page_icon="🔬",
    layout="wide"
)

# Стили CSS для улучшенного отображения
st.markdown("""
<style>
    .main-header {
        font-size: 2.5rem;
        color: #1f77b4;
        text-align: center;
        margin-bottom: 2rem;
    }
    .stats-card {
        background-color: #f0f2f6;
        padding: 1rem;
        border-radius: 0.5rem;
        margin: 0.5rem 0;
    }
    .success-text {
        color: #28a745;
        font-weight: bold;
    }
    .warning-text {
        color: #ffc107;
        font-weight: bold;
    }
</style>
""", unsafe_allow_html=True)

def main():
    st.markdown('<div class="main-header">🔬 Автоматическая сортировка химического анализа</div>', unsafe_allow_html=True)
    
    # Описание приложения
    with st.expander("📖 Инструкция по использованию"):
        st.markdown("""
        **Как использовать:**
        1. Загрузите файл с правильным порядком образцов (формат DOCX или TXT)
        2. Загрузите файл с результатами химического анализа (формат DOCX или TXT)  
        3. Нажмите кнопку "Обработать данные"
        4. Просмотрите результаты и скачайте отсортированные таблицы

        **Поддерживаемые форматы:**
        - Текстовые файлы (.txt)
        - Документы Word (.docx)
        - Файлы должны содержать таблицы в текстовом представлении
        """)
    
    # Загрузка файлов
    col1, col2 = st.columns(2)
    
    with col1:
        st.subheader("📋 Файл с правильным порядком")
        correct_order_file = st.file_uploader(
            "Загрузите файл с правильным порядком образцов",
            type=['txt', 'docx'],
            key="correct_order"
        )
        
        if correct_order_file:
            st.success(f"✅ Файл загружен: {correct_order_file.name}")
            
            # Предпросмотр содержимого
            if st.checkbox("Показать содержимое файла с порядком"):
                content = correct_order_file.getvalue().decode("utf-8")
                st.text_area("Содержимое файла:", content, height=200)
    
    with col2:
        st.subheader("🧪 Файл с химическим анализом")
        chemical_analysis_file = st.file_uploader(
            "Загрузите файл с результатами химического анализа",
            type=['txt', 'docx'],
            key="chemical_analysis"
        )
        
        if chemical_analysis_file:
            st.success(f"✅ Файл загружен: {chemical_analysis_file.name}")
            
            # Предпросмотр содержимого
            if st.checkbox("Показать содержимое файла с анализом"):
                content = chemical_analysis_file.getvalue().decode("utf-8")
                st.text_area("Содержимое файла:", content, height=200)
    
    # Кнопка обработки
    if st.button("🚀 Обработать данные", type="primary"):
        if not correct_order_file or not chemical_analysis_file:
            st.error("❌ Пожалуйста, загрузите оба файла")
            return
        
        try:
            # Чтение файлов
            correct_order_content = correct_order_file.getvalue().decode("utf-8")
            chemical_analysis_content = chemical_analysis_file.getvalue().decode("utf-8")
            
            # Обработка данных
            with st.spinner("🔍 Обрабатываю данные..."):
                final_tables, correct_samples, chemical_tables = process_multiple_files(
                    correct_order_content, 
                    chemical_analysis_content
                )
            
            # Статистика
            stats = get_matching_stats(correct_samples, chemical_tables, final_tables)
            
            # Отображение статистики
            st.subheader("📊 Статистика обработки")
            col1, col2, col3, col4 = st.columns(4)
            
            with col1:
                st.markdown(f'<div class="stats-card">Образцов в правильном порядке: <span class="success-text">{stats["total_correct_samples"]}</span></div>', unsafe_allow_html=True)
            with col2:
                st.markdown(f'<div class="stats-card">Образцов в анализе: <span class="success-text">{stats["total_chemical_samples"]}</span></div>', unsafe_allow_html=True)
            with col3:
                st.markdown(f'<div class="stats-card">Сопоставлено образцов: <span class="success-text">{stats["total_matched_samples"]}</span></div>', unsafe_allow_html=True)
            with col4:
                color_class = "success-text" if stats["matching_rate"] > 80 else "warning-text"
                st.markdown(f'<div class="stats-card">Процент сопоставления: <span class="{color_class}">{stats["matching_rate"]}%</span></div>', unsafe_allow_html=True)
            
            # Отображение результатов
            st.subheader("📋 Результаты сортировки")
            
            for steel_grade, table in final_tables.items():
                with st.expander(f"Марка стали: {steel_grade} ({len(table)} образцов)"):
                    st.dataframe(table, use_container_width=True)
                    
                    # Кнопка скачивания для каждой таблицы
                    excel_buffer = io.BytesIO()
                    with pd.ExcelWriter(excel_buffer, engine='openpyxl') as writer:
                        table.to_excel(writer, sheet_name=steel_grade[:30], index=False)
                    
                    excel_buffer.seek(0)
                    b64 = base64.b64encode(excel_buffer.read()).decode()
                    href = f'<a href="data:application/vnd.openxmlformats-officedocument.spreadsheetml.sheet;base64,{b64}" download="отсортированный_{steel_grade}.xlsx">📥 Скачать таблицу Excel</a>'
                    st.markdown(href, unsafe_allow_html=True)
            
            # Скачивание всех таблиц одним файлом
            if final_tables:
                st.subheader("💾 Пакетное скачивание")
                excel_buffer_all = io.BytesIO()
                with pd.ExcelWriter(excel_buffer_all, engine='openpyxl') as writer:
                    for steel_grade, table in final_tables.items():
                        table.to_excel(writer, sheet_name=steel_grade[:30], index=False)
                
                excel_buffer_all.seek(0)
                b64_all = base64.b64encode(excel_buffer_all.read()).decode()
                href_all = f'<a href="data:application/vnd.openxmlformats-officedocument.spreadsheetml.sheet;base64,{b64_all}" download="все_отсортированные_таблицы.xlsx">📦 Скачать все таблицы (Excel)</a>'
                st.markdown(href_all, unsafe_allow_html=True)
        
        except Exception as e:
            st.error(f"❌ Произошла ошибка при обработке: {str(e)}")
            st.info("💡 Проверьте, что файлы имеют правильный формат и содержат таблицы в текстовом представлении")
    
    # Информация о проекте
    st.markdown("---")
    st.markdown("""
    ### ℹ️ О проекте
    Это веб-приложение автоматически сортирует результаты химического анализа 
    согласно заданному порядку образцов и обновляет названия на правильные.
    
    **Особенности:**
    - Автоматическое сопоставление образцов по идентификаторам
    - Обработка нескольких таблиц в одном файле
    - Поддержка различных форматов названий
    - Экспорт результатов в Excel
    
    **Технологии:** Streamlit, Pandas, Python
    """)

if __name__ == "__main__":
    main()
