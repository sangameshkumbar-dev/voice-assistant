from database.mongodb import client 
try:
    client.admin.command("ping")
    print("successfully connected")
except Exception as e:
    print("connection failed",e)
finally:
    client.close() 