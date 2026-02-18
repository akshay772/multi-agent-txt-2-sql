# Troubleshooting Guide

## Common Errors and Fixes

### ❌ Error: "No such file or directory: 'kb-dzone-gpt-5.pkl'"

**Cause**: The app was trying to load the pickle file with a relative path, but when running from the project root, it couldn't find the file.

**Fix Applied**: Updated `notebooks/campaign_agent.py` to use absolute path:

```python
# Before (broken)
with open('kb-dzone-gpt-5.pkl', 'rb') as f:
    loaded_dict = pickle.load(f)

# After (fixed)
current_dir = os.path.dirname(os.path.abspath(__file__))
pickle_path = os.path.join(current_dir, 'kb-dzone-gpt-5.pkl')
with open(pickle_path, 'rb') as f:
    loaded_dict = pickle.load(f)
```

**Solution**: The fix is already applied. Just restart your Streamlit app:

```bash
streamlit run streamlit_app.py
```

---

### ❌ Error: "Module not found"

**Possible Causes**:
1. Running from wrong directory
2. Missing dependencies
3. Python path not set correctly

**Solutions**:

1. **Ensure you're in the project root**:
   ```bash
   cd /Users/akshaysingh/Documents/GithubProjects/multi-agent-txt-2-sql
   streamlit run streamlit_app.py
   ```

2. **Install all dependencies**:
   ```bash
   pip install -r requirements_streamlit.txt
   ```

3. **Check Python path**:
   ```bash
   python -c "import sys; print('\n'.join(sys.path))"
   ```

---

### ❌ Error: "Database connection failed"

**Possible Causes**:
1. PostgreSQL not running
2. Wrong credentials
3. Database doesn't exist

**Solutions**:

1. **Check PostgreSQL status**:
   ```bash
   # Check if running
   pg_isready

   # Start if not running (macOS)
   brew services start postgresql

   # Start if not running (Linux)
   sudo systemctl start postgresql
   ```

2. **Verify database exists**:
   ```bash
   psql -h localhost -U postgres -l | grep dzone_qa_db
   ```

3. **Test connection**:
   ```bash
   psql -h localhost -U postgres -d dzone_qa_db
   ```

4. **Update connection string** (if needed):

   Edit `notebooks/graph_wrapper.py`:
   ```python
   engine = create_engine('postgresql://user:password@host:port/database')
   ```

---

### ❌ Error: "OpenAI API error"

**Possible Causes**:
1. Missing API key
2. Invalid API key
3. Rate limit exceeded

**Solutions**:

1. **Check .env file**:
   ```bash
   cat .env | grep OPENAI_API_KEY
   ```

2. **Set API key**:
   ```bash
   echo "OPENAI_API_KEY=sk-your-key-here" > .env
   ```

3. **Test API key**:
   ```python
   from openai import OpenAI
   from dotenv import load_dotenv
   import os

   load_dotenv()
   client = OpenAI(api_key=os.getenv("OPENAI_API_KEY"))
   print("API key loaded successfully")
   ```

---

### ❌ Error: "Streamlit port already in use"

**Cause**: Another process is using port 8501

**Solution**:

1. **Kill existing process**:
   ```bash
   # macOS/Linux
   lsof -ti:8501 | xargs kill -9

   # Windows
   netstat -ano | findstr :8501
   taskkill /PID <PID> /F
   ```

2. **Or use different port**:
   ```bash
   streamlit run streamlit_app.py --server.port 8080
   ```

---

### ❌ Error: "ImportError: cannot import name '...'"

**Cause**: Circular imports or missing dependencies

**Solutions**:

1. **Reinstall dependencies**:
   ```bash
   pip uninstall langchain langchain-openai langgraph -y
   pip install langchain langchain-openai langgraph
   ```

2. **Clear Python cache**:
   ```bash
   find . -type d -name __pycache__ -exec rm -r {} +
   find . -type f -name "*.pyc" -delete
   ```

3. **Restart Streamlit**:
   ```bash
   # Press Ctrl+C to stop
   streamlit run streamlit_app.py
   ```

---

### ❌ Error: "Ambiguity detection not working"

**Possible Causes**:
1. OpenAI API issue
2. LLM model not available
3. Prompt error

**Solutions**:

1. **Test ambiguity resolver directly**:
   ```bash
   cd notebooks
   python ambiguity_resolver.py
   ```

2. **Check LLM model**:

   Edit `notebooks/ambiguity_resolver.py`:
   ```python
   # Change model if needed
   ambiguity_llm = ChatOpenAI(model="gpt-4o-mini", temperature=0.0)
   # or
   ambiguity_llm = ChatOpenAI(model="gpt-3.5-turbo", temperature=0.0)
   ```

---

### ❌ Error: "SQLAlchemy error"

**Possible Causes**:
1. Invalid SQL syntax
2. Table doesn't exist
3. Column name mismatch

**Solutions**:

1. **Check SQL query**:
   - View the generated SQL in the UI
   - Test it directly in PostgreSQL:
     ```bash
     psql -h localhost -U postgres -d dzone_qa_db
     # Paste the SQL query
     ```

2. **Verify table names**:
   ```sql
   \dt
   -- List all tables
   ```

3. **Check column names**:
   ```sql
   \d table_name
   -- Show table structure
   ```

---

### ❌ Error: "Streamlit cache issues"

**Symptoms**:
- Old data showing
- Changes not reflecting
- Stale state

**Solutions**:

1. **Clear cache via UI**:
   - Press `C` key in Streamlit app
   - Or click menu → Clear cache

2. **Clear cache via command**:
   ```bash
   streamlit cache clear
   ```

3. **Hard restart**:
   ```bash
   # Stop app (Ctrl+C)
   streamlit cache clear
   streamlit run streamlit_app.py
   ```

---

### ❌ Error: "Graph not compiling"

**Possible Causes**:
1. Syntax error in graph definition
2. Missing node or edge
3. Invalid state type

**Solutions**:

1. **Test graph compilation**:
   ```python
   from graph_wrapper import build_graph
   graph = build_graph()
   print("Graph compiled successfully!")
   ```

2. **Check for errors**:
   ```bash
   python -c "from graph_wrapper import graph_main; print('OK')"
   ```

---

## Performance Issues

### Slow Response Times

**Possible Causes**:
1. Cold start (first query)
2. Complex database query
3. LLM inference time
4. Network latency

**Solutions**:

1. **Optimize database**:
   ```sql
   -- Add indexes
   CREATE INDEX idx_campaign_status ON dz_cs_campaigns(status);
   CREATE INDEX idx_lead_status ON dz_cs_lead_master(status);
   ```

2. **Use faster LLM**:
   - Change to `gpt-4o-mini` instead of `gpt-4`
   - Reduce temperature to 0

3. **Cache results**:
   - Use Streamlit's `@st.cache_data`
   - Cache common queries

---

## Debugging Tips

### Enable Debug Mode

```bash
# Run with debug logging
streamlit run streamlit_app.py --logger.level=debug
```

### Check Logs

```bash
# View Streamlit logs
tail -f ~/.streamlit/logs/streamlit.log
```

### Test Individual Components

```bash
# Test ambiguity resolver
python notebooks/ambiguity_resolver.py

# Test UI formatter
python notebooks/ui_formatter.py

# Test graph wrapper
python -c "from graph_wrapper import process_query; print(process_query('test'))"
```

### Profile Performance

```python
import time

start = time.time()
# Your code here
end = time.time()
print(f"Execution time: {end - start:.2f} seconds")
```

---

## Getting Help

If you encounter an error not listed here:

1. **Check the error message carefully**
   - Read the full traceback
   - Note the file and line number

2. **Search documentation**:
   - `STREAMLIT_README.md`
   - `QUICKSTART_STREAMLIT.md`
   - `PRODUCTION_INTEGRATION_GUIDE.md`

3. **Test components individually**:
   - Isolate the problem
   - Test each module separately

4. **Check logs**:
   - Terminal output
   - Streamlit logs
   - PostgreSQL logs

---

## Quick Fixes Checklist

Before asking for help, try these:

- [ ] Restart Streamlit app
- [ ] Clear Streamlit cache
- [ ] Check .env file exists with valid API key
- [ ] Verify PostgreSQL is running
- [ ] Ensure you're in project root directory
- [ ] Reinstall dependencies: `pip install -r requirements_streamlit.txt`
- [ ] Clear Python cache: `find . -type d -name __pycache__ -exec rm -r {} +`
- [ ] Test database connection
- [ ] Check file paths are correct
- [ ] Verify all required files exist

---

**Last Updated**: 2025-01-11

**Need more help?** Check the main documentation files or create an issue on
GitHub.
