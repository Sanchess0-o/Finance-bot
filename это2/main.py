import sqlite3
from telegram import Update
from telegram.ext import Application, CommandHandler, CallbackContext
from io import BytesIO
import matplotlib.pyplot as plt
from datetime import datetime, timedelta
from config import TOKEN

def add_transac(user_id, amount, category, trans_type):
    conn = sqlite3.connect('db.db')
    c = conn.cursor()
    c.execute('INSERT INTO finance (user_id, amount, category, trans_type) VALUES (?, ?, ?, ?)', 
              (user_id, amount, category, trans_type))
    conn.commit()
    conn.close()

def get_balance(user_id):
    conn = sqlite3.connect('db.db')
    c = conn.cursor()
    c.execute('SELECT SUM(amount) FROM finance WHERE user_id = ? AND trans_type = "income"', (user_id,))
    income = c.fetchone()[0] or 0
    c.execute('SELECT SUM(amount) FROM finance WHERE user_id = ? AND trans_type = "expense"', (user_id,))
    expense = c.fetchone()[0] or 0
    conn.close()
    return income - expense

def get_transactions(user_id, limit=10):
    conn = sqlite3.connect('db.db')
    c = conn.cursor()
    c.execute('''SELECT amount, category, trans_type, date 
                 FROM finance WHERE user_id = ? 
                 ORDER BY date DESC LIMIT ?''', (user_id, limit))
    transactions = c.fetchall()
    conn.close()
    return transactions

def get_category_stats(user_id, trans_type, days=30):
    conn = sqlite3.connect('db.db')
    c = conn.cursor()
    date_limit = (datetime.now() - timedelta(days=days)).strftime('%Y-%m-%d %H:%M:%S')
    c.execute('''SELECT category, SUM(amount) 
                 FROM finance 
                 WHERE user_id = ? AND trans_type = ? AND date > ?
                 GROUP BY category''', (user_id, trans_type, date_limit))
    stats = c.fetchall()
    conn.close()
    return stats

async def add_income(update: Update, context: CallbackContext):
    user_id = update.message.from_user.id
    try:
        amount = float(context.args[0])
        category = ' '.join(context.args[1:]) if len(context.args) > 1 else 'Другое'
        add_transac(user_id, amount, category, 'income')
        balance = get_balance(user_id)
        await update.message.reply_text(
            f'Доход {amount} руб успешно добавлен в категорию "{category}"!\n'
            f'Текущий баланс: {balance:.2f} руб'
        )
    except (IndexError, ValueError):
        await update.message.reply_text(
            'Ошибка. Использование:\n/add_income <сумма> <категория>\n'
            'Пример: /add_income 5000 Зарплата'
        )

async def add_expense(update: Update, context: CallbackContext):
    user_id = update.message.from_user.id
    try:
        amount = float(context.args[0])
        category = ' '.join(context.args[1:]) if len(context.args) > 1 else 'Другое'
        add_transac(user_id, amount, category, 'expense')
        balance = get_balance(user_id)
        await update.message.reply_text(
            f' Расход {amount} руб успешно добавлен в категорию "{category}"!\n'
            f'Текущий баланс: {balance:.2f} руб'
        )
    except (IndexError, ValueError):
        await update.message.reply_text(
            '❌ Ошибка. Использование:\n/add_expense <сумма> <категория>\n'
            'Пример: /add_expense 500 Продукты'
        )

async def balance(update: Update, context: CallbackContext):
    user_id = update.message.from_user.id
    balance = get_balance(user_id)
    await update.message.reply_text(f'Ваш текущий баланс: {balance:.2f} руб')

async def history(update: Update, context: CallbackContext):
    user_id = update.message.from_user.id
    transactions = get_transactions(user_id)
    
    if not transactions:
        await update.message.reply_text('История транзакций пуста')
        return
    
    message = 'Последние транзакции:\n\n'
    for amount, category, trans_type, date in transactions:
        emoji = '📈' if trans_type == 'income' else '📉'
        sign = '+' if trans_type == 'income' else '-'
        message += f'{emoji} {sign}{amount} руб | {category} | {date[:16]}\n'
    
    await update.message.reply_text(message)
async def stats(update: Update, context: CallbackContext):
    user_id = update.message.from_user.id
    
    income_stats = get_category_stats(user_id, 'income')
    expense_stats = get_category_stats(user_id, 'expense')
    
    message = 'Статистика за последние 30 дней:\n\n'
    
    if income_stats:
        message += 'Доходы:\n'
        for category, amount in income_stats:
            message += f'  • {category}: {amount:.2f} руб\n'
        message += f'  Всего: {sum(a for _, a in income_stats):.2f} руб\n\n'
    
    if expense_stats:
        message += 'Расходы:\n'
        for category, amount in expense_stats:
            message += f'  • {category}: {amount:.2f} руб\n'
        message += f'  Всего: {sum(a for _, a in expense_stats):.2f} руб\n'
    
    if not income_stats and not expense_stats:
        message += 'Нет данных за этот период'
    
    await update.message.reply_text(message)

async def chart(update: Update, context: CallbackContext):
    user_id = update.message.from_user.id
    expense_stats = get_category_stats(user_id, 'expense')
    
    if not expense_stats:
        await update.message.reply_text('Недостаточно данных для построения графика')
        return
    
    categories = [cat for cat, _ in expense_stats]
    amounts = [amt for _, amt in expense_stats]
    
    plt.figure(figsize=(10, 6))
    plt.pie(amounts, labels=categories, autopct='%1.1f%%', startangle=90)
    plt.title('Распределение расходов по категориям (30 дней)')
    
    bio = BytesIO()
    plt.savefig(bio, format='png', bbox_inches='tight')
    bio.seek(0)
    plt.close()
    
    await update.message.reply_photo(photo=bio, caption='Ваша диаграмма расходов')

async def start(update: Update, context: CallbackContext):
    start_message = (
        'Приветствую в финансовом боте!\n\n'
        'Здесь вы можете отслеживать свои доходы и расходы.\n'
        'Нужна помощь? Нажмите /help'
    )
    await update.message.reply_text(start_message)

async def help_command(update: Update, context: CallbackContext):
    help_message = (
        'Список команд:\n\n'
        '/add_income <сумма> <категория> - добавить доход\n'
        '/add_expense <сумма> <категория> - добавить расход\n'
        '/balance - показать текущий баланс\n'
        '/history - показать историю транзакций\n'
        '/stats - показать статистику за 30 дней\n'
        '/chart - показать диаграму рахсодов'
    )
    await update.message.reply_text(help_message)

def main():
    application = Application.builder().token(TOKEN).build()

    application.add_handler(CommandHandler("add_income", add_income))
    application.add_handler(CommandHandler("add_expense", add_expense))
    application.add_handler(CommandHandler("balance", balance))
    application.add_handler(CommandHandler("history", history))
    application.add_handler(CommandHandler("stats", stats))
    application.add_handler(CommandHandler("chart", chart))
    application.add_handler(CommandHandler("start", start))
    application.add_handler(CommandHandler("help", help_command))

    application.run_polling()

if __name__== '__main__':
    main()