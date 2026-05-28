# Streaming Testing Guide

## Quick Test Checklist

### Prerequisites
- [ ] Virtual environment activated (`venv\Scripts\activate` on Windows)
- [ ] Dependencies installed (`pip install -r requirements.txt`)
- [ ] Environment variables set (`.env` file with API key)

### Running the Application

```bash
# From project root directory
python run.py
```

This starts both:
- Backend: `http://localhost:8000` (FastAPI)
- Frontend: `http://localhost:8501` (Streamlit)

### Manual Testing Steps

#### 1. Basic Streaming Test
- [ ] Open Streamlit frontend at `http://localhost:8501`
- [ ] Upload a PDF document (use a T&C document, 5-20 pages recommended)
- [ ] Wait for processing to complete
- [ ] Ask a question: "What are the main terms?"
- [ ] **Observe**: Text should appear word-by-word in real-time
- [ ] **Expected**: Response appears gradually, not all at once

#### 2. Multiple Questions Test
- [ ] Ask 2-3 different questions about the same document
- [ ] **Verify**: Each response streams correctly
- [ ] **Verify**: Previous responses are saved in chat history
- [ ] **Verify**: Chat history displays properly

#### 3. Long Response Test
- [ ] Ask a complex question that should generate a longer response
  - Example: "Summarize all the terms and conditions mentioned in this document"
- [ ] **Observe**: Watch the streaming in action
- [ ] **Time**: Note when first words appear vs. total completion time
- [ ] **Expected**: First words within <1 second, full response within 5-10 seconds

#### 4. Error Handling Test
- [ ] Clear chat history and delete cached document
- [ ] Ask a question without uploading a new document
- [ ] **Expected**: Error message appears: "Document not found"
- [ ] **Verify**: Error displays properly without breaking UI

#### 5. Network Conditions Test (Optional)
Using Browser DevTools (F12):
1. Open Network tab
2. Filter to "XHR/Fetch" requests
3. Ask a question
4. **Observe**: `/chat-stream` request streams content
5. **Check**: Response shows chunked delivery in real-time

### Backend Testing

#### Direct API Test (using curl or Postman)

```bash
# 1. First, upload a document to get file_hash
curl -X POST http://localhost:8000/upload \
  -F "file=@your_document.pdf" \
  -s | jq '.file_hash'

# Save the returned file_hash as: HASH=<value>

# 2. Test streaming endpoint
curl -X POST http://localhost:8000/chat-stream \
  -H "Content-Type: application/json" \
  -d '{
    "file_hash": "HASH_VALUE_HERE",
    "question": "What are the main terms?"
  }'
```

**Expected Output** (Server-Sent Events):
```
data: {"content": "The"}
data: {"content": " main"}
data: {"content": " terms"}
data: {"content": " include"}
...
data: [DONE]
```

#### Verify Both Endpoints Work

```bash
# Test non-streaming endpoint (original)
curl -X POST http://localhost:8000/chat \
  -H "Content-Type: application/json" \
  -d '{
    "file_hash": "HASH_VALUE_HERE",
    "question": "What are the main terms?"
  }' \
  -s | jq '.answer'

# Should return complete answer at once (no streaming)
```

### Browser Console Testing

1. Open DevTools (F12)
2. Go to Console tab
3. Ask a question in Streamlit
4. **Check Console**: Should see no JavaScript errors
5. **Check Network tab**: 
   - `/chat-stream` request with status 200
   - Response shows "multipart/event-stream" or "text/event-stream"
   - Chunks arriving over time (not all at once)

### Performance Metrics

#### Baseline (without streaming)
- Total response time: ~5-10 seconds
- User sees nothing until complete

#### With Streaming
- **Time-To-First-Byte**: 200-500ms ✓
- **First visible content**: <1000ms ✓
- **Total response time**: 5-10 seconds (similar)
- **Perceived speed**: 2-3x faster ✓

### Common Issues & Solutions

#### Issue: Responses not streaming
**Solution**:
- Check backend is running: `curl http://localhost:8000/health`
- Check logs for errors: Look at terminal where `python run.py` is running
- Verify JSON import in `frontend/app.py`: `import json` should be present
- Check browser console for JavaScript errors

#### Issue: Partial responses
**Solution**:
- Increase timeout: Edit `REQUEST_TIMEOUT = 120` in `frontend/app.py`
- Check network stability
- Verify LLM API key is valid in `.env`

#### Issue: Response appears all at once
**Solution**:
- Frontend might be falling back to non-streaming
- Check that `stream=True` in `ask_question()` function
- Verify endpoint URL is `/chat-stream` not `/chat`
- Clear browser cache and reload

#### Issue: Error "Request timeout"
**Solution**:
- Complex questions may need more time
- Increase `REQUEST_TIMEOUT` in `frontend/app.py`
- Check backend logs for slow processing
- Reduce PDF size if processing is slow

### Regression Tests

Ensure existing functionality still works:

- [ ] PDF upload still works
- [ ] Summary generation works
- [ ] Non-streaming endpoint (`/chat`) still works
- [ ] Error handling works
- [ ] Document caching works
- [ ] Session management works

### Load Testing (Optional)

```bash
# Install apache-ab
# Run multiple concurrent questions
ab -n 10 -c 5 http://localhost:8000/health

# Monitor backend logs for performance
# Check memory usage during streaming
```

### Success Criteria

✅ **All tests pass if**:
1. Responses stream word-by-word
2. First words appear within <1 second
3. Complete responses are saved in history
4. Error handling works correctly
5. Both endpoints work (`/chat` and `/chat-stream`)
6. Browser console has no errors
7. Network shows chunked delivery
8. Performance is noticeably faster (subjective)

## Reporting Issues

If streaming doesn't work:

1. **Collect information**:
   - Backend logs (full output from terminal)
   - Browser console errors (F12 → Console)
   - Network tab screenshot (F12 → Network)
   - Question asked and expected behavior

2. **Check these files**:
   - `backend/main.py` - Ensure `/chat-stream` endpoint exists
   - `backend/services.py` - Ensure `ask_question_streaming()` exists
   - `frontend/app.py` - Ensure streaming implementation is present

3. **Document**:
   - Exact error messages
   - Steps to reproduce
   - Expected vs. actual behavior
   - Environment (Python version, OS, etc.)

## Reference: Key Files

- `backend/main.py` - Contains `/chat-stream` endpoint
- `backend/services.py` - Contains `ask_question_streaming()` function
- `frontend/app.py` - Contains streaming response handler in `ask_question()`
- `STREAMING_IMPLEMENTATION.md` - Technical details

## Next Steps

Once testing is complete:
1. Commit changes with commit message
2. Deploy to production
3. Monitor user feedback
4. Consider future enhancements (response interruption, progress indicators, etc.)
