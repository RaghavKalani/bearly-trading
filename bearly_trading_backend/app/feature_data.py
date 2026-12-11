from datetime import datetime, timedelta
from math import sin
import hashlib

STOCKS = [
    ("RELIANCE", "Reliance Industries", "Energy", 2450.0),
    ("TCS", "Tata Consultancy Services", "Information Technology", 3890.0),
    ("INFY", "Infosys", "Information Technology", 1785.0),
    ("HDFCBANK", "HDFC Bank", "Financial Services", 1680.0),
    ("ICICIBANK", "ICICI Bank", "Financial Services", 1125.0),
    ("BHARTIARTL", "Bharti Airtel", "Telecommunications", 1420.0),
    ("ITC", "ITC", "Consumer Goods", 465.0),
    ("LT", "Larsen & Toubro", "Industrials", 3550.0),
    ("SUNPHARMA", "Sun Pharmaceutical Industries", "Healthcare", 1725.0),
    ("TATAMOTORS", "Tata Motors", "Automotive", 980.0),
]

PERSONALITIES = [
    "Conservative Investor", "Momentum Trader", "Trend Follower", "Value Investor",
    "Swing Trader", "Diversified Investor", "Aggressive Trader", "Contrarian Trader",
    "Breakout Trader", "Randomised Trader",
]

def _price(symbol, index, candle_index):
    known_prices = {stock_symbol: price for stock_symbol, _, _, price in STOCKS}
    if symbol in known_prices:
        base = known_prices[symbol]
    else:
        base_hash = int(hashlib.sha256(symbol.encode()).hexdigest()[:8], 16)
        base = round(50 + (base_hash % 495001) / 100, 2)
    digest = int(hashlib.sha256(f"{symbol}:{index}".encode()).hexdigest()[:8], 16)
    drift = ((digest % 2001) - 1000) / 100000
    cycle = sin((candle_index + index) / 7.0) * 0.012
    return round(base * (1 + drift + cycle), 2)


LEARNING_MODULES = [
    ("Introduction to Financial Markets", "Understand what financial markets are and why they exist.", "Beginner", 25,
     "Financial markets allow capital to move between investors and organisations while providing a platform for buying and selling financial assets.",
     [
      ("What is a financial market?", "A financial market is a place or system where people and institutions buy and sell financial assets. These assets include stocks, bonds, currencies, and other investment instruments.\n\nFinancial markets connect people who have money to invest with companies and institutions that need capital."),
      ("Why do financial markets exist?", "Companies need money to expand operations, develop products, hire employees, and invest in infrastructure. Financial markets allow companies to raise capital from investors.\n\nInvestors participate in these markets because they expect their investments to increase in value or generate returns."),
      ("Primary and secondary markets", "The primary market is where securities are issued for the first time. For example, when a company launches an Initial Public Offering (IPO), investors can purchase shares directly during the issue.\n\nThe secondary market is where investors buy and sell securities that have already been issued. Stock exchanges provide the infrastructure for these transactions."),
      ("Market participants", "Important market participants include:\n\n- Retail investors: Individuals who invest their own money.\n- Institutional investors: Organisations that invest large amounts of capital.\n- Brokers: Intermediaries that facilitate transactions.\n- Companies: Businesses that issue securities.\n- Exchanges: Platforms that facilitate trading."),
     ]),
    ("Understanding Stocks and Stock Exchanges", "Learn what stocks represent and how stock exchanges work.", "Beginner", 30,
     "Stocks represent ownership in companies, while exchanges provide the infrastructure for trading those shares.",
     [
      ("What is a stock?", "A stock represents a unit of ownership in a company. When an individual purchases shares of a company, they become a shareholder.\n\nThe value of a stock can rise or fall depending on market demand, company performance, economic conditions, and investor expectations."),
      ("Why do companies issue shares?", "Companies issue shares to raise capital. Instead of borrowing all the money they need, they can sell ownership stakes to investors."),
      ("What is a stock exchange?", "A stock exchange is an organised marketplace where securities are traded.\n\nIn India, two major stock exchanges are:\n\n- National Stock Exchange (NSE).\n- Bombay Stock Exchange (BSE)."),
      ("Stock indices", "A stock market index measures the performance of a selected group of stocks.\n\nExamples include:\n\n- NIFTY 50.\n- SENSEX.\nIndices help investors understand the general direction of a section of the stock market."),
      ("Market capitalisation", "Market capitalisation represents the total market value of a company's outstanding shares.\n\nFormula:\n\nMarket Capitalisation = Current Share Price × Total Outstanding Shares.\n\nCompanies are often classified as large-cap, mid-cap, or small-cap based on market capitalisation."),
     ]),
    ("How Stock Trading Works", "Learn how to buy and sell shares using different order types.", "Beginner", 35,
     "Understanding order types and execution is essential before participating in a stock market.",
     [
      ("Buying and selling stocks", "Buying a stock means purchasing shares of a company. Selling a stock means transferring shares that you own to another buyer.\n\nThe difference between the purchase price and selling price contributes to your realised profit or loss."),
      ("Bid and ask prices", "The bid price is the highest price a buyer is currently willing to pay.\n\nThe ask price is the lowest price a seller is currently willing to accept.\n\nThe difference between these prices is called the bid-ask spread."),
      ("Market orders", "A market order instructs the trading system to buy or sell immediately at the best available price.\n\nThe final execution price may differ from the price last displayed."),
      ("Limit orders", "A limit order specifies the maximum price at which a buyer is willing to purchase or the minimum price at which a seller is willing to sell.\n\nA limit order may not execute if the market does not reach the specified price."),
      ("Stop-loss orders", "A stop-loss order is designed to trigger a sale when a stock reaches a specified price.\n\nIt is commonly used as a risk-management mechanism, although execution prices are not guaranteed in all market conditions."),
      ("Trading volume", "Trading volume represents the number of shares traded during a given period.\n\nHigher volume can indicate greater trading activity."),
     ]),
    ("Reading Stock Charts and Candlesticks", "Learn to interpret stock price charts.", "Intermediate", 35,
     "Charts help traders understand historical price behaviour, but historical patterns cannot guarantee future performance.",
     [
      ("What is a stock chart?", "A stock chart visually represents the movement of a stock's price over time.\n\nCharts help traders observe trends, patterns, volatility, and historical price behaviour."),
      ("Candlestick charts", "A candlestick represents price movement over a specific time period.\n\nEach candlestick contains four important values:\n\n- Open: Price at the beginning of the period.\n- High: Highest price reached.\n- Low: Lowest price reached.\n- Close: Price at the end of the period."),
      ("Bullish and bearish candles", "A bullish candle indicates that the closing price was higher than the opening price.\n\nA bearish candle indicates that the closing price was lower than the opening price."),
      ("Timeframes", "Charts can display price movements over different intervals, including:\n\n- 1 minute.\n- 5 minutes.\n- 15 minutes.\n- 1 hour.\n- 1 day.\n- 1 week."),
      ("Support and resistance", "Support is a price area where buying interest has historically been strong enough to prevent or slow further declines.\n\nResistance is a selling-price area where selling pressure has historically slowed or prevented further price increases.\n\nThese levels are not guaranteed to hold."),
     ]),
    ("Risk Management and Trading Psychology", "Understand risk, losses, discipline, and emotional decision-making.", "Intermediate", 40,
     "Risk management and discipline are as important as understanding market opportunities.",
     [
      ("Risk and return", "Risk refers to the possibility that an investment will produce a result different from what was expected, including a loss.\n\nReturn represents the gain or loss generated by an investment.\n\nHigher potential returns often involve higher levels of risk."),
      ("Diversification", "Diversification means spreading investments across different assets, sectors, or companies instead of concentrating everything in one investment.\n\nIt can reduce exposure to individual company or sector-specific risks, although it cannot eliminate all investment risk."),
      ("Position sizing", "Position sizing refers to deciding how much capital to allocate to a particular trade.\n\nIt is important because a large position can expose a portfolio to significant losses if the trade moves unfavourably."),
      ("Stop-loss discipline", "A stop-loss is a predefined exit level intended to limit potential losses.\n\nTraders should understand the limitations of stop orders, including the possibility of execution at a different price."),
      ("Trading psychology", "Fear, greed, overconfidence, and panic can affect trading decisions.\n\nA disciplined trader follows a predefined strategy instead of making impulsive decisions based on short-term emotions."),
      ("Common mistakes", "Trading without understanding the asset.\n\nInvesting all available capital in one stock.\n\nIgnoring risk.\n\nChasing rapidly rising prices.\n\nMaking emotional decisions.\n\nRefusing to acknowledge losses."),
     ]),
    ("Fundamental Analysis", "Learn how to evaluate a company using its business performance and financial information.", "Intermediate to Advanced", 45,
     "Fundamental analysis helps investors understand the financial condition and business performance of a company.",
     [
      ("What is fundamental analysis?", "Fundamental analysis evaluates a company by examining its business model, financial performance, industry position, and economic environment."),
      ("Revenue and profit", "Revenue represents the income generated by a company through its business activities.\n\nProfit is the amount remaining after expenses have been deducted from revenue."),
      ("Earnings per share", "Earnings Per Share (EPS) represents the portion of a company's profit allocated to each outstanding share.\n\nEPS = Net Profit Available to Equity Shareholders / Weighted Average Outstanding Shares."),
      ("Price-to-earnings ratio", "The Price-to-Earnings (P/E) ratio compares a company's share price with its earnings per share.\n\nP/E Ratio = Market Price per Share / Earnings per Share.\n\nIt can help investors compare company valuations, but it should not be interpreted in isolation."),
      ("Balance sheets", "A balance sheet presents a company's assets, liabilities, and shareholders' equity at a particular point in time."),
      ("Cash flow", "Cash flow represents money moving into and out of a business.\n\nOperating cash flow helps indicate whether the company's core operations generate cash."),
     ]),
    ("Technical Analysis and Indicators", "Understand technical indicators and how traders interpret price and volume data.", "Advanced", 50,
     "Technical indicators can help interpret market behaviour, but no indicator guarantees profitable trades.",
     [
      ("What is technical analysis?", "Technical analysis studies historical price and volume data to identify trends, patterns, and potential trading opportunities."),
      ("Moving averages", "A moving average calculates the average price over a selected number of periods.\n\nCommon examples include:\n\n- 20-period moving average.\n- 50-period moving average.\n- 200-period moving average.\nMoving averages can help identify trends and smooth short-term price fluctuations."),
      ("Relative Strength Index", "The Relative Strength Index (RSI) is a momentum indicator that measures the speed and magnitude of recent price changes.\n\nIt ranges from 0 to 100.\n\nValues above 70 are commonly interpreted as potentially overbought, while values below 30 are commonly interpreted as potentially oversold. These are interpretations, not guaranteed reversal signals."),
      ("Moving Average Convergence Divergence", "MACD is a trend-following momentum indicator based on the relationship between two exponential moving averages.\n\nIt consists of:\n\n- MACD line.\n- Signal line.\n- Histogram."),
      ("Bollinger Bands", "Bollinger Bands consist of a moving average and two bands representing standard deviations around that average.\n\nThey help visualise price volatility."),
      ("Indicator limitations", "Indicators are based on historical data. They can produce misleading signals, particularly during volatile or sideways market conditions."),
     ]),
    ("Portfolio Management and Performance", "Learn how to manage a collection of investments and evaluate performance.", "Advanced", 55,
     "Portfolio management focuses on balancing investment allocation, performance, and risk.",
     [
      ("What is a portfolio?", "A portfolio is a collection of financial assets owned by an individual or institution.\n\nIt can contain shares, bonds, funds, and other investment instruments."),
      ("Portfolio allocation", "Portfolio allocation refers to how capital is distributed among different assets.\n\nThe allocation depends on objectives, time horizon, and risk tolerance."),
      ("Unrealised and realised profit/loss", "Unrealised profit or loss represents the difference between the current market value and purchase cost of an asset that is still held.\n\nRealised profit or loss occurs when an asset is sold."),
      ("Portfolio valuation", "Portfolio value is the combined current value of the assets held, plus available cash."),
      ("Return calculation", "Percentage return can be calculated as:\n\nReturn (%) = (Current Value - Initial Value) / Initial Value × 100.\n\nFor a complete portfolio performance calculation, account for deposits, withdrawals, and other cash flows appropriately."),
      ("Rebalancing", "Rebalancing means adjusting portfolio allocations to bring them closer to a chosen target allocation."),
     ]),
    ("Advanced Trading Concepts", "Understand more complex trading mechanisms.", "Very Advanced", 60,
     "Advanced trading instruments introduce additional complexity and risk. Understanding their mechanics is essential before using them.",
     [
      ("Short selling", "Short selling involves selling a borrowed security with the intention of buying it back later at a lower price.\n\nIf the price falls, the short seller may profit. If the price rises, the short seller may incur losses.\n\nShort selling can involve substantial risk."),
      ("Futures contracts", "A futures contract is an agreement to buy or sell an underlying asset at a predetermined price on a specified future date."),
      ("Options contracts", "An option gives its buyer the right, but not the obligation, to buy or sell an underlying asset at a specified price within a specified period or on a specified date, depending on the contract."),
      ("Call and put options", "A call option provides the right to buy the underlying asset.\n\nA put option provides the right to sell the underlying asset."),
      ("Leverage and margin", "Leverage allows traders to control a larger position using a smaller amount of their own capital.\n\nMargin is the capital required to support certain leveraged positions.\n\nLeverage magnifies both gains and losses and can create losses greater than the initial capital committed."),
      ("Liquidity and volatility", "Liquidity describes how easily an asset can be bought or sold without significantly affecting its price.\n\nVolatility describes the extent of price fluctuations over time."),
     ]),
    ("Market Strategy, Trading Systems and Advanced Analysis", "Bring together market knowledge, research, strategy development, and performance evaluation.", "Expert", 65,
     "Successful market simulation and strategy development require consistency, measurement, and continuous evaluation.",
     [
      ("Building a trading strategy", "A trading strategy is a predefined set of rules for entering, managing, and exiting trades.\n\nIt should specify:\n\n- Market or assets being traded.\n- Entry conditions.\n- Exit conditions.\n- Position sizing.\n- Risk limits.\n- Evaluation criteria."),
      ("Backtesting", "Backtesting means testing a strategy against historical market data to evaluate how it would have performed in the past.\n\nBacktesting results do not guarantee future performance."),
      ("Paper trading", "Paper trading is the practice of simulating trades without using real money.\n\nIt allows users to test strategies and understand trading mechanics in a controlled environment."),
      ("Benchmarking", "Benchmarking compares portfolio performance against an appropriate market index or reference measure."),
      ("Performance metrics", "Important metrics include:\n\n- Total return.\n- Percentage return.\n- Maximum drawdown.\n- Win rate.\n- Average profit per winning trade.\n- Average loss per losing trade.\n- Risk-adjusted performance."),
      ("Reviewing performance", "A trader should review completed trades, identify repeated mistakes, evaluate strategy performance, and make improvements based on evidence rather than emotion."),
     ]),
]
