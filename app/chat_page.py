import os
import sys
import streamlit as st



def chat_page():
    # the chatbot files live in the chatbot folder
    chatbot_folder = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "chatbot")
    if chatbot_folder not in sys.path:
        sys.path.append(chatbot_folder)
    import customer_chat   # type: ignore

    st.header("Support chat")
    st.caption("Ask about your orders, delivery, policies or products. "
               "To cancel an order or ask for a refund, type for example: cancel ORD-004548")
    customer_id = st.session_state["customer_id"]

    if "chat_history" not in st.session_state:
        st.session_state["chat_history"] = []
    history = st.session_state["chat_history"]

    for message in history:
        with st.chat_message(message["role"]):
            st.write(message["text"])

    # a cancel or refund waits here until the customer presses a button
    pending = st.session_state.get("pending_action")
    if pending is not None:
        left, right = st.columns(2)
        if left.button("Yes, go ahead", key="confirm_action"):
            history.append({"role": "assistant", "text": customer_chat.run_action(pending, customer_id)})
            st.session_state["pending_action"] = None
            st.rerun()
        if right.button("No, leave it", key="cancel_action"):
            history.append({"role": "assistant", "text": "Okay, nothing was changed."})
            st.session_state["pending_action"] = None
            st.rerun()

    question = st.chat_input("Type your question")
    if question:
        history.append({"role": "user", "text": question})
        with st.spinner("Thinking..."):
            answer, new_pending = customer_chat.answer_customer(question, customer_id)
        history.append({"role": "assistant", "text": answer})
        st.session_state["pending_action"] = new_pending
        st.rerun()