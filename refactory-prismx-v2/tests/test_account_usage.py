import importlib.util
from pathlib import Path
import unittest
s=importlib.util.spec_from_file_location('account_usage',Path(__file__).resolve().parents[1]/'account_usage.py');m=importlib.util.module_from_spec(s);s.loader.exec_module(m)
class UsageTests(unittest.TestCase):
 def test_cumulative_stream_usage_counted_once(self):
  e={'data':{'stream':[{'type':'chunk','chunk':{'type':'usage','usage':{'totalTokens':10}}},{'type':'chunk','chunk':{'type':'usage','usage':{'totalTokens':25}}}]}}
  self.assertEqual(m.event_usage(e),{'totalTokens':25})
 def test_retry_usage_and_title_requests_included(self):
  es=[{'type':'assistant/message','usage':{'inputTokens':7,'outputTokens':3,'totalTokens':10}},{'type':'assistant/attempt','usage':{'inputTokens':1,'outputTokens':1,'totalTokens':2}},{'type':'session/title-llm-request','usage':None}]
  r=m.summarize(es);self.assertEqual(r['recorded_request_events'],3);self.assertEqual(r['observed_counters']['totalTokens'],12);self.assertEqual(r['requests_without_positive_usage'],1)
 def test_zero_cache_omission_only_normalized_on_positive_usage(self):
  r=m.summarize([{'type':'assistant/message','usage':{'inputTokens':7,'outputTokens':3,'totalTokens':10}}]);self.assertEqual(r['observed_counters']['cacheWriteTokens'],0)
  r=m.summarize([{'type':'assistant/attempt','usage':None}]);self.assertEqual(r['observed_counters'],{});self.assertEqual(r['requests_without_positive_usage'],1)
 def test_cached_reads_not_added_twice(self):
  r=m.summarize([{'type':'assistant/message','usage':{'inputTokens':7,'cacheReadTokens':20,'outputTokens':3,'totalTokens':30}}]);self.assertEqual(r['observed_counters']['totalTokens'],30)
if __name__=='__main__':unittest.main()
